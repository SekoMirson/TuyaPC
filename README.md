<img src="assets/icon.png" width="96" align="right" alt="TuyaPC logosu">

# TuyaPC

Tuya / Smart Life IR kumandalarınızı ve kameralarınızı Windows bilgisayardan kullanmak için masaüstü uygulaması. Python ve PyQt5 ile yazıldı; Tuya Cloud API'sini kullanır.

![Kameralar](docs/kameralar.png)

## Özellikler

- **Kameralar:** Tüm kameralar ızgarada canlı görünür. Çift tıklayınca büyür, **Kaydet** fotoğraf alır, kopan bağlantı kendini yeniler.
- **PTZ:** Döner kameralarda ◀ ▲ ▼ ▶ tuşları çıkar; basılı tuttukça kamera döner, bırakınca durur.
- **IR kumanda:** IR cihazına bağlı kumandalar ve tuşları listelenir; tuşa basınca komut gönderilir. Öğretilmiş (DIY) tuşlar da çalışır.
- **Klima paneli:** Klima kumandalarında mod, sıcaklık ve fan ayarı.
- **Tüm cihazlar:** Hesaptaki cihazlar, kategori kodları ve çevrimiçi durumlarıyla listelenir.

| IR kumanda | Klima |
|---|---|
| ![IR kumanda](docs/ir-kumanda.png) | ![Klima](docs/klima.png) |

*Ekran görüntüleri demo verisiyle alınmıştır.*

## Gereksinimler

- Windows, Python 3.10+
- [ffmpeg](https://ffmpeg.org/) (kameralar için, `PATH` içinde olmalı)
- [go2rtc](https://github.com/AlexxIT/go2rtc) (yalnızca WebRTC destekleyen kameralar için, aşağıya bakın)
- Tuya Developer Platform'da bir Cloud projesi

## Kurulum

```powershell
git clone https://github.com/SekoMirson/TuyaPC.git
cd TuyaPC
pip install -r requirements.txt
python main.py
```

ffmpeg yoksa:

```powershell
winget install Gyan.FFmpeg
```

### WebRTC kameralar (go2rtc)

Bazı Tuya kameraları RTSP/HLS adresi vermez, yalnızca WebRTC destekler (Tuya hata `100003` döner). TuyaPC bu kameralar için [go2rtc](https://github.com/AlexxIT/go2rtc/releases)'yi kullanır:

1. Releases sayfasından `go2rtc_win64.zip` dosyasını indirin.
2. İçindeki exe'yi `go2rtc.exe` adıyla `main.py` / `TuyaPC.exe` dosyasının yanına koyun.

TuyaPC gerektiğinde go2rtc'yi arka planda başlatır. go2rtc kameraya Tuya Cloud üzerinden bağlanır, görüntüyü yalnızca `127.0.0.1` adresinde sunar ve TuyaPC kapanınca kapanır.

## Tuya ayarları

1. [platform.tuya.com](https://platform.tuya.com) üzerinde bir **Cloud projesi** açın. Veri merkezi, Tuya/Smart Life uygulamanızın bölgesiyle aynı olmalı.
2. Projenin **Devices > Link App Account** bölümünden uygulama hesabınızı QR kodla bağlayın.
3. **Service API** sekmesinde şu servisleri yetkilendirin:
   - IoT Core
   - IR Control Hub Open Service
   - IoT Video Live Stream (kameralar için)
4. **Devices** listesinde IR cihazlarının izni **Controllable** olmalı. **Read** ise **Change** ile değiştirin.
5. Projenin **Overview** sekmesindeki **Access ID** ve **Access Secret** değerlerini TuyaPC'de **Ayarlar** penceresine girin.

## Ayarlar (`config.json`)

Uygulama ayarları `config.json` dosyasına kaydeder. Bu dosya anahtarlarınızı içerdiği için `.gitignore` ile depoya hiç gönderilmez. Şablon için [`config.example.json`](config.example.json) dosyasına bakın.

| Alan | Açıklama |
|---|---|
| `access_id`, `access_secret` | Tuya Cloud projesinin anahtarları |
| `region` | `eu`, `eu-w`, `us`, `us-e`, `cn`, `in`, `sg` |
| `stream_type` | `rtsp` veya `hls`; kamera açılmazsa diğerini deneyin |
| `video_size` | Görüntünün çözüleceği boyut, örn. `[1280, 720]` |
| `camera_categories` | Kamera sayılan Tuya kategori kodları |
| `ir_categories` | IR cihazı sayılan Tuya kategori kodları |

Bir cihaz beklediğiniz sekmede görünmüyorsa **Tüm cihazlar** sekmesindeki kategori kodunu ilgili listeye ekleyin.

## Exe oluşturma

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name TuyaPC --icon assets\icon.ico --add-data "assets;assets" main.py
```

`dist\TuyaPC.exe` oluşur. Exe, ayarlarını kendi yanındaki `config.json` dosyasında tutar; `go2rtc.exe` de aynı klasörde olmalı.

## Bilinen sınırlar

- Ses yok.
- Çevrimdışı kameralar için Tuya akış adresi vermez.
- Tuya deneme planında denetlenebilir cihaz sayısı sınırlıdır ve IoT Core süresi dolunca uzatılması gerekir.
