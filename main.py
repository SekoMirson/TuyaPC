"""TuyaPC - Tuya kameralarını izleme ve IR kumanda (PyQt5)."""
import json
import math
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from PyQt5 import sip
from PyQt5.QtCore import QObject, QRunnable, Qt, QThread, QThreadPool, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QPalette, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from tuya_api import AC_CATEGORY, REGIONS, TuyaClient, TuyaError

# Exe olarak çalışırken ayarlar exe dosyasının yanında durur
BASE_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
SNAPSHOT_DIR = BASE_DIR / "snapshots"
# Exe içine gömülen dosyalar (logo) PyInstaller'ın açtığı geçici klasörde durur
ASSETS_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "assets"
DEFAULT_CONFIG = {
    "access_id": "",
    "access_secret": "",
    "region": "eu",
    "stream_type": "rtsp",
    "video_size": [1280, 720],
    "camera_categories": ["sp", "cdsxj"],
    "ir_categories": ["wnykq", "hwktwkq", "wsdykq"],
}


# --- tema -----------------------------------------------------------------

ACCENT = "#4f8cff"
STYLE = """
* { font-family: "Segoe UI"; font-size: 10pt; color: #e6e9ef; }
QMainWindow, QDialog { background: #0f1115; }
QWidget#page { background: #0f1115; }
QToolTip { background: #1d212a; color: #e6e9ef; border: 1px solid #2c323d; padding: 4px; }

QToolBar { background: #151820; border: none; border-bottom: 1px solid #232833;
           padding: 6px 10px; spacing: 6px; }
QToolBar QLabel#brand { font-size: 13pt; font-weight: 600; padding: 0 14px 0 6px; }
QToolBar QToolButton { background: transparent; border: 1px solid transparent;
                       border-radius: 8px; padding: 6px 14px; }
QToolBar QToolButton:hover { background: #222733; border-color: #2c323d; }
QToolBar QToolButton:pressed { background: #2a3040; }
QToolBar QToolButton:disabled { color: #5c6370; }

QTabWidget::pane { border: none; background: #0f1115; }
QTabBar { background: #151820; qproperty-drawBase: 0; }
QTabWidget::tab-bar { left: 8px; }
QTabBar::tab { background: transparent; color: #8b93a1; padding: 10px 20px;
               border: none; border-bottom: 2px solid transparent; margin-right: 2px; }
QTabBar::tab:hover { color: #e6e9ef; }
QTabBar::tab:selected { color: #ffffff; border-bottom: 2px solid ACCENT; }

QPushButton { background: #1d212a; border: 1px solid #2c323d; border-radius: 8px;
              padding: 7px 14px; }
QPushButton:hover { background: #252a35; border-color: #3a4150; }
QPushButton:pressed { background: #2d3341; }
QPushButton:disabled { color: #5c6370; }
QPushButton[accent="true"] { background: ACCENT; border-color: ACCENT; color: #ffffff;
                             font-weight: 600; }
QPushButton[accent="true"]:hover { background: #6a9dff; }
QPushButton[accent="true"]:pressed { background: #3f74d6; }
QPushButton#ptz { padding: 6px 0; min-width: 34px; max-width: 34px; font-family: "Segoe UI Symbol"; }
QPushButton#key { min-height: 44px; font-weight: 500; }
QPushButton#key:hover { border-color: ACCENT; }

QGroupBox { background: #171a21; border: 1px solid #232833; border-radius: 12px;
            margin-top: 0; padding: 38px 12px 12px 12px; }
QGroupBox::title { subcontrol-origin: padding; subcontrol-position: top left;
                   left: 14px; top: 10px; font-weight: 600; font-size: 11pt; }

QLabel#video { background: #07080b; color: #5c6370; border-radius: 8px; }
QLabel#status { color: #8b93a1; }
QLabel#status[state="live"] { color: #3ddc84; }
QLabel#status[state="error"] { color: #ff6b6b; }
QLabel#muted { color: #8b93a1; font-size: 9pt; font-weight: 600; }
QLabel#empty { color: #8b93a1; font-size: 12pt; }

QLineEdit, QComboBox, QSpinBox { background: #1d212a; border: 1px solid #2c323d;
    border-radius: 8px; padding: 6px 10px; selection-background-color: ACCENT; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: ACCENT; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView { background: #1d212a; border: 1px solid #2c323d;
    selection-background-color: ACCENT; outline: none; }
QSpinBox::up-button, QSpinBox::down-button { width: 18px; border: none; background: transparent; }

QListWidget { background: #171a21; border: 1px solid #232833; border-radius: 10px;
              padding: 6px; outline: none; }
QListWidget::item { padding: 9px 10px; border-radius: 6px; }
QListWidget::item:hover { background: #1f2430; }
QListWidget::item:selected { background: #24324d; color: #ffffff; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #2c323d; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #3a4150; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle { background: transparent; width: 8px; }

QStatusBar { background: #151820; color: #8b93a1; border-top: 1px solid #232833;
             padding-left: 10px; }
QMessageBox QLabel { color: #e6e9ef; }
""".replace("ACCENT", ACCENT)


def apply_theme(app):
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in ((QPalette.Window, "#0f1115"), (QPalette.WindowText, "#e6e9ef"),
                        (QPalette.Base, "#1d212a"), (QPalette.AlternateBase, "#171a21"),
                        (QPalette.Text, "#e6e9ef"), (QPalette.Button, "#1d212a"),
                        (QPalette.ButtonText, "#e6e9ef"), (QPalette.Highlight, ACCENT),
                        (QPalette.HighlightedText, "#ffffff"),
                        (QPalette.ToolTipBase, "#1d212a"), (QPalette.ToolTipText, "#e6e9ef")):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def accent(button):
    button.setProperty("accent", True)
    return button


def load_config(path=CONFIG_PATH):
    config = dict(DEFAULT_CONFIG)
    if path.exists():
        config.update(json.loads(path.read_text(encoding="utf-8")))
    return config


def save_config(config, path=CONFIG_PATH):
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")


# --- arka plan işleri -----------------------------------------------------

class TaskSignals(QObject):
    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    finished = pyqtSignal()


class Task(QRunnable):
    def __init__(self, function):
        super().__init__()
        self.setAutoDelete(False)
        self.function = function
        self.signals = TaskSignals()

    def run(self):
        try:
            result = self.function()
        except Exception as error:  # hata arayüzde gösterilir
            self.signals.failed.emit(str(error))
        else:
            self.signals.done.emit(result)
        self.signals.finished.emit()


_running_tasks = set()


def alive(widget):
    """Arka plan yanıtı geldiğinde pencere öğesi hâlâ duruyor mu?"""
    return not sip.isdeleted(widget)


def run_task(function, on_done, on_failed, pool=None):
    task = Task(function)
    _running_tasks.add(task)
    task.signals.done.connect(on_done)
    task.signals.failed.connect(on_failed)
    task.signals.finished.connect(lambda: _running_tasks.discard(task))
    (pool or QThreadPool.globalInstance()).start(task)


# --- kamera ---------------------------------------------------------------

class Go2rtc:
    """Yalnızca WebRTC destekleyen kameralar için yerel go2rtc köprüsü.

    go2rtc kameraya Tuya Cloud üzerinden WebRTC ile bağlanır ve görüntüyü
    yalnızca bu bilgisayardan erişilebilen bir RTSP adresinde sunar.
    """
    CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def __init__(self):
        self._lock = threading.Lock()
        self._process = None
        self._streams = {}
        self._rtsp_port = None

    @staticmethod
    def executable():
        local = BASE_DIR / "go2rtc.exe"
        return str(local) if local.exists() else shutil.which("go2rtc")

    @staticmethod
    def _free_port():
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]

    def url(self, name, source):
        """`name` akışının yerel RTSP adresi; gerekirse go2rtc'yi (yeniden) başlatır."""
        with self._lock:
            running = self._process and self._process.poll() is None
            if not running or self._streams.get(name) != source:
                self._streams[name] = source
                self._restart()
            return f"rtsp://127.0.0.1:{self._rtsp_port}/{name}"

    def _restart(self):
        program = self.executable()
        if not program:
            raise RuntimeError(
                "Bu kamera yalnızca WebRTC destekliyor; go2rtc.exe gerekli (README'ye bakın)")
        self._kill()
        self._rtsp_port = self._free_port()
        config = {
            "api": {"listen": ""},
            "rtsp": {"listen": f"127.0.0.1:{self._rtsp_port}"},
            "webrtc": {"listen": ""},
            "log": {"level": "error"},
            "streams": {name: [source] for name, source in self._streams.items()},
        }
        self._process = subprocess.Popen(
            [program, "-config", json.dumps(config)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=self.CREATE_NO_WINDOW)
        for _ in range(50):  # RTSP portu açılana kadar en fazla 5 sn bekle
            if self._process.poll() is not None:
                raise RuntimeError("go2rtc başlatılamadı")
            try:
                socket.create_connection(("127.0.0.1", self._rtsp_port), 0.1).close()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("go2rtc yanıt vermiyor")

    def _kill(self):
        if self._process:
            self._process.kill()
            self._process.wait()
            self._process = None

    def stop(self):
        with self._lock:
            self._kill()
            self._streams.clear()


GO2RTC = Go2rtc()


def camera_url(client, device_id, stream_type):
    """Önce Tuya'nın RTSP/HLS adresini dener; vermezse go2rtc (WebRTC) kullanır."""
    try:
        return client.stream_url(device_id, stream_type)
    except TuyaError:
        return GO2RTC.url(device_id, client.webrtc_source(device_id))


class StreamThread(QThread):
    """Akış adresini alır, ffmpeg ile çözer; koparsa yeni adresle bağlanır."""
    status = pyqtSignal(str)
    MAX_FAILURES = 5

    def __init__(self, get_url, size, retry_seconds=3):
        super().__init__()
        self.get_url = get_url
        self.width, self.height = size
        self.retry_seconds = retry_seconds
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._process = None
        self._frame = None

    def take_frame(self):
        with self._lock:
            frame, self._frame = self._frame, None
        return frame

    def stop(self):
        self._stop.set()
        with self._lock:
            if self._process:
                self._process.kill()

    def run(self):
        failures = 0
        while not self._stop.is_set():
            self.status.emit("Bağlanıyor…")
            try:
                got_frames, error = self._play(self.get_url())
            except Exception as exc:
                got_frames, error = False, str(exc)
            if self._stop.is_set():
                break
            failures = 1 if got_frames else failures + 1
            if failures >= self.MAX_FAILURES:
                self.status.emit(f"Durdu: {error}")
                return
            self.status.emit(f"Yeniden bağlanılıyor… {error}")
            self._stop.wait(self.retry_seconds)
        self.status.emit("Kapalı")

    def _command(self, url):
        options = []
        if url.startswith("rtsp"):
            options = ["-rtsp_transport", "tcp", "-timeout", "15000000"]
        elif url.startswith("http"):
            options = ["-rw_timeout", "15000000"]
        w, h = self.width, self.height
        scale = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                 f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
        return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                *options, "-i", url, "-an", "-vf", scale,
                "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]

    def _play(self, url):
        frame_size = self.width * self.height * 3
        got_frames = False
        with tempfile.TemporaryFile() as errors:
            with self._lock:
                if self._stop.is_set():
                    return False, ""
                self._process = subprocess.Popen(
                    self._command(url), stdout=subprocess.PIPE, stderr=errors,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            process = self._process
            try:
                while not self._stop.is_set():
                    data = process.stdout.read(frame_size)
                    if len(data) < frame_size:
                        break
                    image = QImage(data, self.width, self.height, self.width * 3,
                                   QImage.Format_RGB888).copy()
                    with self._lock:
                        self._frame = image
                    if not got_frames:
                        got_frames = True
                        self.status.emit("Canlı")
            finally:
                with self._lock:
                    self._process = None
                process.kill()
                process.stdout.close()
                process.wait()
            errors.seek(0)
            lines = errors.read().decode("utf-8", "replace").strip().splitlines()
        # İmzalı akış adresini ekranda gösterme
        message = lines[-1].replace(url, "<akış>") if lines else "akış sona erdi"
        return got_frames, message


class VideoLabel(QLabel):
    double_clicked = pyqtSignal()

    def __init__(self):
        super().__init__("Kapalı")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(320, 180)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setObjectName("video")
        self.image = None

    def show_image(self, image):
        self.image = image
        self.setPixmap(QPixmap.fromImage(image).scaled(
            self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def mouseDoubleClickEvent(self, event):
        self.double_clicked.emit()


class PtzPad(QWidget):
    """Basılı tutulunca kamerayı döndüren, bırakınca durduran yön tuşları."""
    # Tuya ptz_control: 0 yukarı, 2 sağ, 4 aşağı, 6 sol
    DIRECTIONS = [("◀", "6", "Sola"), ("▲", "0", "Yukarı"),
                  ("▼", "4", "Aşağı"), ("▶", "2", "Sağa")]

    def __init__(self, send):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        for symbol, value, tip in self.DIRECTIONS:
            button = QPushButton(symbol)
            button.setObjectName("ptz")
            button.setToolTip(f"{tip} (basılı tutun)")
            button.pressed.connect(lambda v=value: send("ptz_control", v))
            button.released.connect(lambda: send("ptz_stop", True))
            layout.addWidget(button)


class CameraTile(QGroupBox):
    zoom = pyqtSignal(object)

    def __init__(self, device, get_url, size, client=None, command_pool=None):
        super().__init__(("●  " if device["online"] else "○  ") + device["name"]
                         + ("" if device["online"] else "  · çevrimdışı"))
        self.device = device
        self.get_url = get_url
        self.size_ = size
        self.client = client
        self.command_pool = command_pool
        self.thread = None
        self.ptz = PtzPad(self.send_command)
        self.ptz.hide()
        self.video = VideoLabel()
        self.video.double_clicked.connect(lambda: self.zoom.emit(self))
        self.status = QLabel("Kapalı")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.toggle = accent(QPushButton("▶  İzle"))
        self.toggle.clicked.connect(self.on_toggle)
        snapshot = QPushButton("📷  Kaydet")
        snapshot.clicked.connect(self.save_snapshot)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(self.toggle)
        bar.addWidget(snapshot)
        bar.addWidget(self.ptz)
        bar.addWidget(self.status, 1)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(self.video, 1)
        layout.addLayout(bar)

        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.refresh)

    def on_toggle(self):
        if self.thread:
            self.stop()
        else:
            self.start()

    def start(self):
        self.thread = StreamThread(self.get_url, self.size_)
        self.thread.status.connect(self.set_status)
        self.thread.finished.connect(self.on_finished)
        self.thread.start()
        self.timer.start()
        self.toggle.setText("■  Durdur")

    def stop(self):
        if self.thread:
            self.toggle.setEnabled(False)
            self.thread.stop()

    def on_finished(self):
        self.timer.stop()
        self.thread = None
        self.toggle.setEnabled(True)
        self.toggle.setText("▶  İzle")

    def set_status(self, text):
        state = ("live" if text == "Canlı"
                 else "error" if text.startswith(("Durdu", "Yeniden", "PTZ:")) else "")
        self.status.setText(text)
        self.status.setProperty("state", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def refresh(self):
        frame = self.thread.take_frame() if self.thread else None
        if frame is not None:
            self.video.show_image(frame)

    def set_functions(self, codes):
        self.ptz.setVisible({"ptz_control", "ptz_stop"} <= codes)

    def send_command(self, code, value):
        # Tek iş parçacıklı havuz: "dur" komutu "dön" komutunu asla geçemez
        device_id, client = self.device["id"], self.client
        def show(text):
            if alive(self):
                self.set_status(text)

        run_task(lambda: client.send_command(device_id, code, value),
                 lambda ok: ok or show("PTZ: cihaz kabul etmedi"),
                 lambda error: show(f"PTZ: {error}"),
                 self.command_pool)

    def save_snapshot(self):
        if self.video.image is None:
            self.status.setText("Kaydedilecek görüntü yok")
            return
        SNAPSHOT_DIR.mkdir(exist_ok=True)
        name = f"{self.device['id']}_{datetime.now():%Y%m%d_%H%M%S}.png"
        ok = self.video.image.save(str(SNAPSHOT_DIR / name))
        self.status.setText(f"Kaydedildi: {name}" if ok else "Kaydedilemedi")


class CameraTab(QWidget):
    def __init__(self):
        super().__init__()
        self.tiles = []
        self.zoomed = None
        self.command_pool = QThreadPool(self)
        self.command_pool.setMaxThreadCount(1)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(16, 16, 16, 16)
        self.grid.setSpacing(14)
        self.empty = QLabel("Kamera bulunamadı. Ayarları kontrol edip Yenile'ye basın.")
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignCenter)
        self.grid.addWidget(self.empty)

    def set_cameras(self, cameras, client, config):
        self.stop_all()
        for tile in self.tiles:
            self.grid.removeWidget(tile)
            tile.hide()
            tile.deleteLater()
        self.tiles, self.zoomed = [], None
        self.empty.setVisible(not cameras)
        columns = max(1, math.ceil(math.sqrt(len(cameras))))
        for index, device in enumerate(cameras):
            tile = CameraTile(
                device,
                lambda d=device: camera_url(client, d["id"], config["stream_type"]),
                config["video_size"], client, self.command_pool)
            tile.zoom.connect(self.on_zoom)
            self.grid.addWidget(tile, index // columns, index % columns)
            self.tiles.append(tile)
            run_task(lambda d=device: client.function_codes(d["id"]),
                     lambda codes, t=tile: alive(t) and t.set_functions(codes),
                     lambda _error: None)

    def on_zoom(self, tile):
        """Çift tıklama: kamerayı büyüt / ızgaraya dön."""
        self.zoomed = None if self.zoomed is tile else tile
        for other in self.tiles:
            other.setVisible(self.zoomed in (None, other))

    def stop_all(self):
        threads = [tile.thread for tile in self.tiles if tile.thread]
        for thread in threads:
            thread.stop()
        for thread in threads:
            thread.wait()


# --- IR -------------------------------------------------------------------

class AcPanel(QGroupBox):
    MODES = ["Soğutma", "Isıtma", "Otomatik", "Fan", "Nem alma"]
    WINDS = ["Otomatik", "Düşük", "Orta", "Yüksek"]
    send = pyqtSignal(int, int, int, int)

    def __init__(self):
        super().__init__("Klima")
        self.mode = QComboBox()
        self.mode.addItems(self.MODES)
        self.temp = QSpinBox()
        self.temp.setRange(16, 30)
        self.temp.setValue(24)
        self.temp.setSuffix(" °C")
        self.wind = QComboBox()
        self.wind.addItems(self.WINDS)
        on = accent(QPushButton("Aç / Uygula"))
        off = QPushButton("Kapat")
        on.clicked.connect(lambda: self.emit_send(1))
        off.clicked.connect(lambda: self.emit_send(0))
        form = QFormLayout(self)
        form.addRow("Mod", self.mode)
        form.addRow("Sıcaklık", self.temp)
        form.addRow("Fan", self.wind)
        form.addRow(on, off)

    def emit_send(self, power):
        self.send.emit(power, self.mode.currentIndex(), self.temp.value(),
                       self.wind.currentIndex())

    def set_status(self, status):
        for key, setter in (("mode", self.mode.setCurrentIndex),
                            ("temp", self.temp.setValue),
                            ("wind", self.wind.setCurrentIndex)):
            try:
                setter(int(status[key]))
            except (KeyError, TypeError, ValueError):
                pass


class IrTab(QWidget):
    message = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.client = None
        self.remote = None
        self.hub_id = None
        self.hubs = QComboBox()
        self.hubs.currentIndexChanged.connect(self.load_remotes)
        self.remotes = QListWidget()
        self.remotes.currentItemChanged.connect(self.load_keys)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(16, 16, 8, 16)
        left_layout.setSpacing(8)
        left_layout.addWidget(self.section("IR CİHAZI"))
        left_layout.addWidget(self.hubs)
        left_layout.addSpacing(6)
        left_layout.addWidget(self.section("KUMANDALAR"))
        left_layout.addWidget(self.remotes)

        self.ac = AcPanel()
        self.ac.hide()
        self.ac.send.connect(self.send_ac)
        self.keys = QWidget()
        self.keys_grid = QGridLayout(self.keys)
        self.keys_grid.setAlignment(Qt.AlignTop)
        self.keys_grid.setSpacing(10)
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.keys)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 16, 16, 16)
        right_layout.addWidget(self.section("TUŞLAR"))
        right_layout.addWidget(self.ac)
        right_layout.addWidget(scroll, 1)
        right_layout.addStretch()

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 3)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

    @staticmethod
    def section(text):
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    def set_hubs(self, hubs, client):
        self.client = client
        self.hubs.blockSignals(True)
        self.hubs.clear()
        for hub in hubs:
            self.hubs.addItem(hub["name"] + ("" if hub["online"] else " (çevrimdışı)"),
                              hub["id"])
        self.hubs.blockSignals(False)
        self.load_remotes()

    def clear_keys(self):
        self.remote = None
        self.ac.hide()
        self.scroll.show()
        while self.keys_grid.count():
            self.keys_grid.takeAt(0).widget().deleteLater()

    def load_remotes(self):
        self.remotes.clear()
        self.clear_keys()
        self.hub_id = hub_id = self.hubs.currentData()
        if hub_id is None:
            return
        client = self.client

        def done(remotes):
            if hub_id != self.hub_id or client is not self.client:
                return
            self.remotes.clear()
            for remote in remotes:
                item = QListWidgetItem(remote.get("remote_name") or remote["remote_id"])
                item.setData(Qt.UserRole, remote)
                self.remotes.addItem(item)
            self.message.emit(f"{len(remotes)} kumanda bulundu")

        run_task(lambda: client.ir_remotes(hub_id), done, self.message.emit)

    def load_keys(self, item, _previous=None):
        self.clear_keys()
        if item is None:
            return
        self.remote = remote = item.data(Qt.UserRole)
        client, hub_id, remote_id = self.client, self.hub_id, remote["remote_id"]

        def keys_done(keys):
            if self.remote is not remote:
                return
            for index, key in enumerate(keys):
                button = QPushButton(key["label"])
                button.setObjectName("key")
                button.clicked.connect(
                    lambda _=False, k=key: self.send_key(remote_id, k))
                self.keys_grid.addWidget(button, index // 4, index % 4)

        def status_done(status):
            if self.remote is remote:
                self.ac.set_status(status)

        if str(remote.get("category_id")) == AC_CATEGORY:
            self.ac.show()
            self.scroll.hide()
            run_task(lambda: client.ac_status(hub_id, remote_id), status_done,
                     self.message.emit)
        else:
            run_task(lambda: client.ir_keys(hub_id, remote), keys_done,
                     self.message.emit)

    def send_key(self, remote_id, key):
        client, hub_id = self.client, self.hub_id
        run_task(lambda: client.ir_send(hub_id, remote_id, key["send"]),
                 lambda ok: self.report(key["label"], ok), self.message.emit)

    def send_ac(self, power, mode, temp, wind):
        client, hub_id, remote_id = self.client, self.hub_id, self.remote["remote_id"]
        run_task(lambda: client.ac_send(hub_id, remote_id, power, mode, temp, wind),
                 lambda ok: self.report("Klima komutu", ok), self.message.emit)

    def report(self, label, ok):
        self.message.emit(f"{label}: " + ("gönderildi" if ok else "cihaz kabul etmedi"))


# --- ana pencere ----------------------------------------------------------

class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tuya ayarları")
        self.access_id = QLineEdit(config["access_id"])
        self.access_secret = QLineEdit(config["access_secret"])
        self.access_secret.setEchoMode(QLineEdit.Password)
        self.region = QComboBox()
        self.region.addItems(REGIONS)
        self.region.setCurrentText(config["region"])
        self.stream_type = QComboBox()
        self.stream_type.addItems(["rtsp", "hls"])
        self.stream_type.setCurrentText(config["stream_type"])
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.Cancel).setText("İptal")
        accent(buttons.button(QDialogButtonBox.Save))
        self.setMinimumWidth(420)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)
        form.addRow("Access ID", self.access_id)
        form.addRow("Access Secret", self.access_secret)
        form.addRow("Veri merkezi", self.region)
        form.addRow("Akış türü", self.stream_type)
        form.addRow(buttons)

    def values(self):
        return {
            "access_id": self.access_id.text().strip(),
            "access_secret": self.access_secret.text().strip(),
            "region": self.region.currentText(),
            "stream_type": self.stream_type.currentText(),
        }


class MainWindow(QMainWindow):
    def __init__(self, config, client_factory=TuyaClient):
        super().__init__()
        self.config = config
        self.client_factory = client_factory
        self.client = None
        self.setWindowTitle("TuyaPC")
        self.resize(1100, 700)
        self.cameras = CameraTab()
        self.ir = IrTab()
        self.ir.message.connect(self.show_message)
        self.devices = QListWidget()
        devices_page = QWidget()
        devices_layout = QVBoxLayout(devices_page)
        devices_layout.setContentsMargins(16, 16, 16, 16)
        devices_layout.addWidget(self.devices)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(self.cameras, "Kameralar")
        tabs.addTab(self.ir, "IR Kumanda")
        tabs.addTab(devices_page, "Tüm cihazlar")
        self.setCentralWidget(tabs)
        toolbar = self.addToolBar("Araçlar")
        toolbar.setMovable(False)
        toolbar.toggleViewAction().setVisible(False)
        logo = QLabel()
        logo.setPixmap(QIcon(str(ASSETS_DIR / "icon.png")).pixmap(28, 28))
        toolbar.addWidget(logo)
        brand = QLabel("TuyaPC")
        brand.setObjectName("brand")
        toolbar.addWidget(brand)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(spacer)
        self.refresh_action = toolbar.addAction("⟳  Yenile", self.refresh)
        toolbar.addAction("⚙  Ayarlar", self.open_settings)

    def show_message(self, text):
        self.statusBar().showMessage(text)

    def open_settings(self):
        dialog = SettingsDialog(self.config, self)
        if dialog.exec_() == QDialog.Accepted:
            self.config.update(dialog.values())
            save_config(self.config)
            self.refresh()

    def refresh(self):
        if not (self.config["access_id"] and self.config["access_secret"]):
            self.show_message("Önce Ayarlar'dan Access ID ve Secret girin")
            return
        client = self.client_factory(self.config["access_id"],
                                     self.config["access_secret"],
                                     self.config["region"])
        self.refresh_action.setEnabled(False)
        self.show_message("Cihazlar alınıyor…")

        def done(devices):
            self.refresh_action.setEnabled(True)
            self.client = client
            self.show_devices(devices)

        def failed(text):
            self.refresh_action.setEnabled(True)
            self.show_message(text)

        run_task(client.devices, done, failed)

    def show_devices(self, devices):
        config = self.config
        self.devices.clear()
        for d in devices:
            dot = "●" if d["online"] else "○"
            state = "çevrimiçi" if d["online"] else "çevrimdışı"
            item = QListWidgetItem(f"{dot}  {d['name']}     {d['category']}  ·  {state}  ·  {d['id']}")
            item.setForeground(QColor("#e6e9ef" if d["online"] else "#6b7280"))
            self.devices.addItem(item)
        self.cameras.set_cameras(
            [d for d in devices if d["category"] in config["camera_categories"]],
            self.client, config)
        self.ir.set_hubs(
            [d for d in devices if d["category"] in config["ir_categories"]],
            self.client)
        self.show_message(f"{len(devices)} cihaz bulundu")

    def closeEvent(self, event):
        self.cameras.stop_all()
        GO2RTC.stop()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    app.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))
    if sys.platform == "win32":  # görev çubuğunda Python yerine TuyaPC logosu
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TuyaPC")
    try:
        config = load_config()
    except ValueError as error:
        QMessageBox.critical(None, "TuyaPC", f"config.json okunamadı:\n{error}")
        return 1
    if not shutil.which("ffmpeg"):
        QMessageBox.warning(None, "TuyaPC", "ffmpeg bulunamadı; kameralar açılmaz.")
    window = MainWindow(config)
    window.show()
    if config["access_id"]:
        window.refresh()
    else:
        QTimer.singleShot(0, window.open_settings)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
