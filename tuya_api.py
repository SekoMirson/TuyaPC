"""Tuya Cloud OpenAPI istemcisi (imza, token, cihaz, IR ve kamera çağrıları)."""
import hashlib
import hmac
import json
import threading
import time
import urllib.parse
import uuid

import requests

REGIONS = {
    "eu": "https://openapi.tuyaeu.com",
    "eu-w": "https://openapi-weaz.tuyaeu.com",
    "us": "https://openapi.tuyaus.com",
    "us-e": "https://openapi-ueaz.tuyaus.com",
    "cn": "https://openapi.tuyacn.com",
    "in": "https://openapi.tuyain.com",
    "sg": "https://openapi-sg.iotbing.com",
}

TOKEN_INVALID_CODES = {1010, 1011}
AC_CATEGORY = "5"
DIY_CATEGORY = "999"


class TuyaError(Exception):
    def __init__(self, code, msg):
        super().__init__(f"Tuya hatası {code}: {msg}")
        self.code = code


class TuyaClient:
    def __init__(self, access_id, access_secret, region="eu", base_url=None):
        self.access_id = access_id
        self.access_secret = access_secret
        self.base_url = base_url or REGIONS[region]
        self._token = ""
        self._token_expires = 0.0
        self._lock = threading.Lock()

    # --- imza / istek -----------------------------------------------------

    def _headers(self, method, path, query, body, token):
        url = path
        if query:
            url += "?" + "&".join(f"{k}={query[k]}" for k in sorted(query))
        body_hash = hashlib.sha256(body.encode()).hexdigest()
        # Ortadaki boş satır: imzaya katılan ek başlık yok
        string_to_sign = "\n".join([method, body_hash, "", url])
        t = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex
        payload = self.access_id + token + t + nonce + string_to_sign
        sign = hmac.new(
            self.access_secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest().upper()
        headers = {
            "client_id": self.access_id,
            "sign": sign,
            "sign_method": "HMAC-SHA256",
            "t": t,
            "nonce": nonce,
            "Content-Type": "application/json",
        }
        if token:
            headers["access_token"] = token
        return headers

    def _send(self, method, path, query=None, body=None, token=""):
        query = {k: str(v) for k, v in (query or {}).items()}
        text = "" if body is None else json.dumps(body, separators=(",", ":"))
        response = requests.request(
            method,
            self.base_url + path,
            params=sorted(query.items()),
            data=text.encode() if text else None,
            headers=self._headers(method, path, query, text, token),
            timeout=15,
        )
        try:
            data = response.json()
        except ValueError:
            raise TuyaError(response.status_code, "geçersiz (JSON olmayan) yanıt")
        if not data.get("success"):
            raise TuyaError(data.get("code", response.status_code), data.get("msg", ""))
        return data.get("result")

    def _get_token(self, rejected=None):
        """Geçerli token; `rejected` sunucunun reddettiği token ise yenilenir."""
        with self._lock:
            if self._token == rejected or time.time() > self._token_expires - 60:
                result = self._send("GET", "/v1.0/token", {"grant_type": 1})
                self._token = result["access_token"]
                self._token_expires = time.time() + result["expire_time"]
            return self._token

    def request(self, method, path, query=None, body=None):
        token = self._get_token()
        try:
            return self._send(method, path, query, body, token)
        except TuyaError as error:
            if error.code not in TOKEN_INVALID_CODES:
                raise
            return self._send(method, path, query, body, self._get_token(token))

    # --- cihazlar ---------------------------------------------------------

    def devices(self):
        """Uygulama hesabına bağlı cihazlar; boşsa projeye ait cihazlar."""
        found, query = [], {"size": 50}
        while True:
            page = self.request(
                "GET", "/v1.0/iot-01/associated-users/devices", query) or {}
            found += page.get("devices") or []
            if not page.get("has_more") or not page.get("last_row_key"):
                break
            query["last_row_key"] = page["last_row_key"]
        if not found:
            query = {"page_size": 20}
            while True:
                page = self.request("GET", "/v2.0/cloud/thing/device", query) or []
                found += page
                if len(page) < 20:
                    break
                query["last_id"] = page[-1]["id"]
        return [
            {
                "id": d["id"],
                "name": d.get("customName") or d.get("name") or d["id"],
                "category": d.get("category", ""),
                "online": bool(d.get("online", d.get("isOnline", False))),
            }
            for d in found
        ]

    # --- IR ---------------------------------------------------------------

    def ir_remotes(self, hub_id):
        return self.request("GET", f"/v2.0/infrareds/{hub_id}/remotes") or []

    def ir_keys(self, hub_id, remote):
        """Arayüzün beklediği düğme listesi: [{"label", "send"}]."""
        remote_id = remote["remote_id"]
        if str(remote.get("category_id")) == DIY_CATEGORY:
            codes = self.request(
                "GET", f"/v1.0/infrareds/{hub_id}/remotes/{remote_id}/learning-codes") or []
            return [
                {"label": c.get("key_name") or c.get("name") or str(c.get("id")),
                 "send": ("learned", {"code": c["code"]})}
                for c in codes
            ]
        result = self.request(
            "GET", f"/v2.0/infrareds/{hub_id}/remotes/{remote_id}/keys") or {}
        category = result.get("category_id") or remote.get("category_id")
        return [
            {"label": k.get("key_name") or k["key"],
             "send": ("raw", {"category_id": category,
                              "key_id": k.get("key_id"), "key": k["key"]})}
            for k in result.get("key_list") or []
        ]

    def ir_send(self, hub_id, remote_id, send):
        kind, body = send
        path = (f"/v1.0/infrareds/{hub_id}/remotes/{remote_id}/learning-codes"
                if kind == "learned"
                else f"/v2.0/infrareds/{hub_id}/remotes/{remote_id}/raw/command")
        return self.request("POST", path, body=body)

    def ac_status(self, hub_id, remote_id):
        return self.request(
            "GET", f"/v2.0/infrareds/{hub_id}/remotes/{remote_id}/ac/status") or {}

    def ac_send(self, hub_id, remote_id, power, mode, temp, wind):
        return self.request(
            "POST",
            f"/v2.0/infrareds/{hub_id}/air-conditioners/{remote_id}/scenes/command",
            body={"power": power, "mode": mode, "temp": temp, "wind": wind},
        )

    # --- kamera -----------------------------------------------------------

    def function_codes(self, device_id):
        result = self.request("GET", f"/v1.0/devices/{device_id}/functions") or {}
        return {f["code"] for f in result.get("functions") or []}

    def send_command(self, device_id, code, value):
        return self.request(
            "POST", f"/v1.0/iot-03/devices/{device_id}/commands",
            body={"commands": [{"code": code, "value": value}]})

    def webrtc_source(self, device_id):
        """go2rtc'nin Tuya Cloud üzerinden WebRTC ile bağlanacağı kaynak adresi."""
        uid = self.request("GET", f"/v1.0/devices/{device_id}")["uid"]
        host = self.base_url.split("://", 1)[1]
        query = urllib.parse.urlencode({
            "device_id": device_id, "uid": uid,
            "client_id": self.access_id, "client_secret": self.access_secret,
        })
        return f"tuya://{host}?{query}"

    def stream_url(self, device_id, stream_type="rtsp"):
        result = self.request(
            "POST", f"/v1.0/devices/{device_id}/stream/actions/allocate",
            body={"type": stream_type})
        return result["url"]
