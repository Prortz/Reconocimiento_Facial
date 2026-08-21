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
LIVENESS_THRESHOLD = float(os.getenv("LIVENESS_THRESHOLD", "0.45"))  # Minimum liveness confidence score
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
