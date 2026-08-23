"""
camera.py — Ultra-lightweight Camera Manager
Persistent background RTSP reader: one thread keeps connection open.
Snapshots return instantly from the frame buffer — zero reconnect overhead.
Compatible with Mercusys MC 200_209c, EZVIZ, and local webcam.
"""
import os
import cv2
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional, Any, Dict

# FFMPEG: TCP transport, 2s socket timeout, no buffering
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
    "rtsp_transport;tcp|stimeout;2000000|fflags;nobuffer|flags;low_delay"
)

from backend.config import (
    SNAPSHOTS_DIR,
    RTSP_URL,
    RTSP_TIMEOUT_SECONDS,
    MERCUSYS_USER, MERCUSYS_PASS, MERCUSYS_IP, MERCUSYS_PORT, MERCUSYS_STREAM_PATH,
    MERCUSYS_RTSP_URL,
    ACTIVE_CAMERA_SOURCE,
    ENABLE_FALLBACK_LOCAL_CAM,
    LOCAL_CAM_INDEX,
)

logger = logging.getLogger("CameraModule")

# RTSP paths to try for Mercusys MC200 (ordered by likelihood)
MERCUSYS_PATHS = ["/stream1", "/stream2", "/h264/ch1/main/", "/h264_stream", "/live/ch00_0"]


# ─── Persistent RTSP Background Reader ──────────────────────────────────────

class RTSPReader:
    """
    Single daemon thread that keeps an RTSP connection open.
    Clients read .frame directly — zero reconnect overhead on snapshot.
    Auto-retries with backoff on disconnection.
    """

    def __init__(self):
        self.frame: Optional[Any] = None
        self.frame_lock = threading.Lock()
        self.connected: bool = False
        self.error: str = ""
        self._url: str = ""
        self._running: bool = False
        self._thread: Optional[threading.Thread] = None

    def start(self, rtsp_url: str):
        self.stop()
        self._url = rtsp_url
        self._running = True
        self.connected = False
        self.error = ""
        self.frame = None
        self._thread = threading.Thread(target=self._loop, daemon=True, name="RTSPReader")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        self._thread = None
        self.connected = False
        self.frame = None

    def get_frame(self) -> Optional[Any]:
        with self.frame_lock:
            return self.frame.copy() if self.frame is not None else None

    def _loop(self):
        backoff = 2.0
        while self._running:
            cap = None
            try:
                logger.info(f"RTSPReader: Conectando → {self._url}")
                cap = cv2.VideoCapture(self._url, cv2.CAP_FFMPEG)
                if not cap.isOpened():
                    raise RuntimeError("cap.isOpened() = False")
                self.connected = True
                self.error = ""
                backoff = 2.0
                logger.info(f"RTSPReader: ✅ Conectado → {self._url}")
                while self._running:
                    ret, frame = cap.read()
                    if not ret or frame is None:
                        logger.warning("RTSPReader: Frame perdido, reconectando...")
                        break
                    with self.frame_lock:
                        self.frame = frame
            except Exception as e:
                self.error = str(e)
                logger.warning(f"RTSPReader: Error — {e}")
            finally:
                if cap:
                    cap.release()
                self.connected = False
            if self._running:
                time.sleep(backoff)
                backoff = min(backoff * 1.5, 15.0)


# ─── Camera Manager ──────────────────────────────────────────────────────────

class CameraManager:
    """
    Ultra-lightweight camera manager.
    - WEBCAM: uses local webcam only when a snapshot is needed.
    - MERCUSYS/EZVIZ/CUSTOM: RTSPReader runs in background; snapshots are instant.
    - MJPEG stream for browser reads from RTSPReader buffer (no extra connection).
    """

    def __init__(self):
        self.snapshots_dir = Path(SNAPSHOTS_DIR)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)

        self.active_source: str = ACTIVE_CAMERA_SOURCE
        self.mercusys_user: str = MERCUSYS_USER
        self.mercusys_pass: str = MERCUSYS_PASS
        self.mercusys_ip: str = MERCUSYS_IP
        self.mercusys_port: int = MERCUSYS_PORT
        self.mercusys_stream_path: str = MERCUSYS_STREAM_PATH
        self.custom_rtsp_url: str = ""

        self._reader = RTSPReader()
        self._lock = threading.Lock()

    # ── URL helpers ─────────────────────────────────────────────────────────

    def build_mercusys_url(self, path: Optional[str] = None) -> str:
        p = path or self.mercusys_stream_path
        return f"rtsp://{self.mercusys_user}:{self.mercusys_pass}@{self.mercusys_ip}:{self.mercusys_port}{p}"

    def get_rtsp_url(self) -> str:
        if self.active_source == "MERCUSYS":
            return self.build_mercusys_url()
        if self.active_source == "CUSTOM" and self.custom_rtsp_url:
            return self.custom_rtsp_url
        return RTSP_URL

    def validate_ip(self, ip: str) -> Tuple[bool, str]:
        if not ip:
            return False, "IP vacía"
        parts = ip.split(".")
        if len(parts) != 4:
            return False, f"IP '{ip}' incompleta (necesita 4 octetos)"
        for p in parts:
            if not p.isdigit() or not (0 <= int(p) <= 255):
                return False, f"Octeto inválido: '{p}'"
        return True, ""

    # ── Source management ────────────────────────────────────────────────────

    def set_active_source(self, source: str, ip: Optional[str] = None,
                          user: Optional[str] = None, password: Optional[str] = None,
                          stream_path: Optional[str] = None,
                          custom_url: Optional[str] = None) -> Dict[str, Any]:
        """Switch camera source. Restarts background reader if IP camera selected."""
        with self._lock:
            src = source.upper()
            if src in ("WEBCAM", "MERCUSYS", "EZVIZ", "CUSTOM"):
                self.active_source = src
            if ip:
                self.mercusys_ip = ip
            if user:
                self.mercusys_user = user
            if password:
                self.mercusys_pass = password
            if stream_path:
                self.mercusys_stream_path = stream_path
            if custom_url:
                self.custom_rtsp_url = custom_url

            # (Re)start background reader for IP cameras
            if self.active_source == "WEBCAM":
                self._reader.stop()
                logger.info("CameraManager: Modo WEBCAM — reader detenido")
            else:
                self._start_reader_with_autodiscover()

        logger.info(f"Cámara activa cambiada a: {self.active_source}")
        return self.get_camera_info()

    def _start_reader_with_autodiscover(self):
        """Try each Mercusys path in order; start persistent reader on first working one."""
        if self.active_source != "MERCUSYS":
            self._reader.start(self.get_rtsp_url())
            return

        # Try to find a working path (probe with 4.5s timeout each — Mercusys needs ~3s to respond)
        for path in [self.mercusys_stream_path] + [p for p in MERCUSYS_PATHS if p != self.mercusys_stream_path]:
            url = self.build_mercusys_url(path)
            result = [False]

            def _probe(u=url, r=result):
                cap = cv2.VideoCapture(u, cv2.CAP_FFMPEG)
                if cap.isOpened():
                    ret, frame = cap.read()
                    if ret and frame is not None and frame.size > 0:
                        r[0] = True
                cap.release()

            t = threading.Thread(target=_probe, daemon=True)
            t.start()
            t.join(timeout=4.5)

            if result[0]:
                logger.info(f"RTSP autodiscover: ruta funcional = {path}")
                self.mercusys_stream_path = path
                self._reader.start(self.build_mercusys_url(path))
                return

        # Start reader anyway with /stream1 (will retry internally with backoff)
        logger.warning("RTSP autodiscover: ninguna ruta respondió — iniciando reader con /stream1")
        self._reader.start(self.build_mercusys_url("/stream1"))

    def get_camera_info(self) -> Dict[str, Any]:
        return {
            "active_source": self.active_source,
            "mercusys_ip": self.mercusys_ip,
            "mercusys_user": self.mercusys_user,
            "mercusys_url": self.build_mercusys_url(),
            "rtsp_url": self.get_rtsp_url(),
            "rtsp_connected": self._reader.connected,
            "rtsp_error": self._reader.error,
            "available_sources": [
                {"id": "WEBCAM",    "name": "💻 Cámara Web Local (Navegador/USB)"},
                {"id": "MERCUSYS",  "name": f"🎥 Mercusys MC 200_209c ({self.mercusys_ip})"},
                {"id": "EZVIZ",     "name": "📹 Cámara IP EZVIZ (RTSP)"},
                {"id": "CUSTOM",    "name": "⚙️ Cámara RTSP Personalizada"},
            ],
        }

    # ── Snapshot ─────────────────────────────────────────────────────────────

    def capture_snapshot(self) -> Tuple[bool, Optional[str], str, str]:
        """
        Returns a snapshot instantly.
        WEBCAM: opens local cam (fast, <200ms).
        IP cam: reads from background reader buffer (instant, 0ms if connected).
        Returns: (success, rel_path, source_used, error_msg)
        """
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"snap_{ts}.jpg"
        save_path = self.snapshots_dir / filename
        rel_path = f"/snapshots/{filename}"

        if self.active_source == "WEBCAM":
            return self._snapshot_local(save_path, rel_path)

        # IP camera: try buffer first (instant)
        frame = self._reader.get_frame()
        if frame is not None:
            cv2.imwrite(str(save_path), frame)
            return True, rel_path, f"{self.active_source}_RTSP", ""

        # Buffer empty (reader still connecting) — fallback to local if enabled
        err = self._reader.error or "Buffer RTSP vacío (conectando...)"
        logger.warning(f"Snapshot: sin frame de {self.active_source}: {err}")

        if ENABLE_FALLBACK_LOCAL_CAM:
            return self._snapshot_local(save_path, rel_path, fallback=True)

        return False, None, "NONE", err

    def _snapshot_local(self, save_path, rel_path, fallback=False) -> Tuple[bool, Optional[str], str, str]:
        try:
            cap = cv2.VideoCapture(LOCAL_CAM_INDEX)
            if not cap.isOpened():
                return False, None, "LOCAL_WEBCAM", "No se pudo abrir cámara local"
            # Flush buffer with 2 reads
            cap.read()
            ret, frame = cap.read()
            cap.release()
            if ret and frame is not None and frame.size > 0:
                cv2.imwrite(str(save_path), frame)
                src = "LOCAL_WEBCAM_FALLBACK" if fallback else "LOCAL_WEBCAM"
                return True, rel_path, src, ""
            return False, None, "LOCAL_WEBCAM", "Fotograma vacío"
        except Exception as e:
            return False, None, "LOCAL_WEBCAM", str(e)

    # ── MJPEG stream for browser ──────────────────────────────────────────────

    def generate_mjpeg_stream(self):
        """
        High-speed MJPEG stream for browser <img> tag.
        Reads directly from RTSPReader buffer — no extra RTSP connection.
        Shows status frame while connecting.
        """
        import numpy as np

        ENCODE_PARAMS = [int(cv2.IMWRITE_JPEG_QUALITY), 70]  # 70% quality = fast

        def _status_frame(msg: str, detail: str = "") -> bytes:
            img = np.zeros((480, 640, 3), dtype=np.uint8)
            img[:] = (20, 15, 30)
            cv2.putText(img, msg,    (30, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 180, 255), 2)
            cv2.putText(img, detail, (30, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (160, 160, 160), 1)
            _, jpg = cv2.imencode(".jpg", img, ENCODE_PARAMS)
            return jpg.tobytes()

        # Ensure reader is running for IP cameras
        if self.active_source != "WEBCAM" and not self._reader._running:
            self._start_reader_with_autodiscover()

        while True:
            if self.active_source == "WEBCAM":
                # For WEBCAM, just show a placeholder (browser handles webcam via getUserMedia)
                data = _status_frame("Modo WEBCAM activo", "Use la camara del navegador para reconocimiento")
            else:
                frame = self._reader.get_frame()
                if frame is not None:
                    ret, jpg = cv2.imencode(".jpg", frame, ENCODE_PARAMS)
                    data = jpg.tobytes() if ret else _status_frame("Error codificando frame")
                else:
                    err = self._reader.error or "Conectando..."
                    data = _status_frame(f"{self.active_source}: {err}", f"IP: {self.mercusys_ip}")

            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n")
            time.sleep(0.040)  # ~25 FPS max


camera_system = CameraManager()
