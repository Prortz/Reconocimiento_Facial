import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

FACES_DIR = DATA_DIR / "faces"
FACES_DIR.mkdir(exist_ok=True)

SNAPSHOTS_DIR = DATA_DIR / "snapshots"
SNAPSHOTS_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "facial_db.sqlite"

# Deep Learning Face Recognition Settings
FACE_MODEL = os.getenv("FACE_MODEL", "ArcFace")           # SOTA Model: "ArcFace", "Facenet512", or "VGG-Face"
FACE_DETECTOR = os.getenv("FACE_DETECTOR", "yunet")       # Modern Detector: "yunet", "retinaface", "mediapipe", "opencv"
FACE_SIMILARITY_THRESHOLD = float(os.getenv("FACE_SIMILARITY_THRESHOLD", "0.65"))  # Similarity score threshold (0.0 to 1.0)
ENABLE_LIVENESS_DETECTION = os.getenv("ENABLE_LIVENESS_DETECTION", "True").lower() == "true"  # Antifraude
LIVENESS_THRESHOLD = float(os.getenv("LIVENESS_THRESHOLD", "0.10"))  # Very low for RTSP/H264 cameras (real faces score ~0.3-0.6)
COOLDOWN_SECONDS = 15                                      # Cooldown before logging same person again
LOG_RETENTION_DAYS = int(os.getenv("LOG_RETENTION_DAYS", "30")) # Retention policy for access logs (in days)

# Hardware Settings
#HARDWARE_MODE = os.getenv("HARDWARE_MODE", "SERIAL")  # "SIMULATION", "SERIAL", or "WEBHOOK"
#SERIAL_PORT = os.getenv("SERIAL_PORT", "COM3")
HARDWARE_MODE = "SERIAL"
SERIAL_PORT = "COM3"
SERIAL_BAUDRATE = int(os.getenv("SERIAL_BAUDRATE", "9600"))
ESP32_WEBHOOK_URL = os.getenv("ESP32_WEBHOOK_URL", "http://192.168.1.100/unlock")

# Gemini AI Key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# IP Camera & RTSP Settings (EZVIZ & Mercusys MC 200_209c)
RTSP_USER = os.getenv("RTSP_USER", "admin")
RTSP_VERIFICATION_CODE = os.getenv("RTSP_VERIFICATION_CODE", "VERIFICATION_CODE")
RTSP_IP = os.getenv("RTSP_IP", "192.168.1.100")
RTSP_PORT = int(os.getenv("RTSP_PORT", "554"))
RTSP_STREAM_PATH = os.getenv("RTSP_STREAM_PATH", "/h264/ch1/main/")

DEFAULT_RTSP_URL = f"rtsp://{RTSP_USER}:{RTSP_VERIFICATION_CODE}@{RTSP_IP}:{RTSP_PORT}{RTSP_STREAM_PATH}"
RTSP_URL = os.getenv("RTSP_URL", DEFAULT_RTSP_URL)
RTSP_TIMEOUT_SECONDS = float(os.getenv("RTSP_TIMEOUT_SECONDS", "3.0"))

# Mercusys MC 200_209c IP Camera Settings
MERCUSYS_USER = os.getenv("MERCUSYS_USER", "admin")
MERCUSYS_PASS = os.getenv("MERCUSYS_PASS", "admin123")
MERCUSYS_IP = os.getenv("MERCUSYS_IP", "192.168.100.59")  # IP completa con 4 octetos
MERCUSYS_PORT = int(os.getenv("MERCUSYS_PORT", "554"))
# Mercusys MC200: Main stream = /stream1, Sub stream = /stream2
MERCUSYS_STREAM_PATH = os.getenv("MERCUSYS_STREAM_PATH", "/stream1")
DEFAULT_MERCUSYS_URL = f"rtsp://{MERCUSYS_USER}:{MERCUSYS_PASS}@{MERCUSYS_IP}:{MERCUSYS_PORT}{MERCUSYS_STREAM_PATH}"
MERCUSYS_RTSP_URL = os.getenv("MERCUSYS_RTSP_URL", DEFAULT_MERCUSYS_URL)

# Active Camera Selection ("WEBCAM", "MERCUSYS", "EZVIZ")
ACTIVE_CAMERA_SOURCE = os.getenv("ACTIVE_CAMERA_SOURCE", "WEBCAM")

# Local Camera Fallback Settings (Laptop/Webcam)
ENABLE_FALLBACK_LOCAL_CAM = os.getenv("ENABLE_FALLBACK_LOCAL_CAM", "True").lower() == "true"
LOCAL_CAM_INDEX = int(os.getenv("LOCAL_CAM_INDEX", "0"))

# Image Preprocessing & Laplacian Blur Filter Settings
ENABLE_PREPROCESSING = os.getenv("ENABLE_PREPROCESSING", "True").lower() == "true"
# Lowered from 25.0 → 12.0: H.264/RTSP compression reduces sharpness of face chips naturally
MIN_LAPLACIAN_SHARPNESS = float(os.getenv("MIN_LAPLACIAN_SHARPNESS", "12.0"))
ENABLE_CLAHE_ENHANCEMENT = os.getenv("ENABLE_CLAHE_ENHANCEMENT", "True").lower() == "true"
