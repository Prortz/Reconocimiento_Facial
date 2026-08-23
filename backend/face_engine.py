import threading
from pathlib import Path
import cv2
import numpy as np
import base64
import time
import json
import uuid
import logging
import urllib.request
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session

from backend.config import (
    SNAPSHOTS_DIR, FACES_DIR, FACE_SIMILARITY_THRESHOLD,
    COOLDOWN_SECONDS, FACE_MODEL, FACE_DETECTOR,
    ENABLE_LIVENESS_DETECTION, LIVENESS_THRESHOLD,
    ENABLE_PREPROCESSING, MIN_LAPLACIAN_SHARPNESS, ENABLE_CLAHE_ENHANCEMENT
)
from backend.database import User, AccessLog, log_event
from backend.hardware_controller import hardware_system


logger = logging.getLogger("FaceEngine")

# Memory cache for last recognition timestamps per user/person
last_log_times: Dict[str, float] = {}
user_last_event_type: Dict[str, str] = {}  # Tracks "ENTRY" or "EXIT" state

# Thread-safe lazy loading for DeepFace
_deepface_module = None
_deepface_lock = threading.Lock()

def get_deepface():
    global _deepface_module
    if _deepface_module is None:
        with _deepface_lock:
            if _deepface_module is None:
                try:
                    from deepface import DeepFace
                    _deepface_module = DeepFace
                    logger.info("DeepFace module loaded successfully.")
                except Exception as e:
                    logger.error(f"Error loading DeepFace: {e}")
                    _deepface_module = False
    return _deepface_module if _deepface_module is not False else None


class FaceEngine:
    def __init__(self):
        # Setup models directory
        self.models_dir = Path(__file__).resolve().parent / "models"
        self.models_dir.mkdir(exist_ok=True)
        
        # Thread lock for OpenCV YuNet (not thread-safe across concurrent FastAPI requests)
        self._yunet_lock = threading.Lock()

        # 1. Setup YuNet ONNX face detector
        self.yunet_model_path = self.models_dir / "face_detection_yunet_2023mar.onnx"
        self.yunet_detector = None
        self._init_yunet()


        # 2. Setup Haar Cascade Fallback
        cascade_local = Path(__file__).resolve().parent / "haarcascade_frontalface_default.xml"
        if cascade_local.exists():
            self.face_cascade = cv2.CascadeClassifier(str(cascade_local))
        else:
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    def _init_yunet(self):
        """Downloads YuNet ONNX model if missing and initializes cv2.FaceDetectorYN."""
        try:
            if not self.yunet_model_path.exists():
                logger.info("Downloading YuNet ONNX face detection model...")
                url = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
                urllib.request.urlretrieve(url, str(self.yunet_model_path))
                logger.info("YuNet ONNX model downloaded successfully.")

            if self.yunet_model_path.exists():
                self.yunet_detector = cv2.FaceDetectorYN.create(
                    model=str(self.yunet_model_path),
                    config="",
                    input_size=(320, 320),
                    score_threshold=0.6,
                    nms_threshold=0.3,
                    top_k=5000
                )
                logger.info("YuNet FaceDetectorYN initialized.")
        except Exception as e:
            logger.warning(f"Could not initialize YuNet detector: {e}. Will use fallback cascade/DeepFace.")

    def base64_to_image(self, base64_string: str) -> Optional[np.ndarray]:
        """Converts a base64 encoded image string to OpenCV BGR image format."""
        try:
            if not base64_string or not isinstance(base64_string, str):
                return None
            if "," in base64_string:
                base64_string = base64_string.split(",")[1]
            image_bytes = base64.b64decode(base64_string)
            if not image_bytes:
                return None
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None or not isinstance(img, np.ndarray) or img.size == 0 or len(img.shape) < 2:
                return None
            return img
        except Exception as e:
            logger.error(f"Error decoding base64 image: {e}")
            return None

    def align_face(self, img: np.ndarray, right_eye: Tuple[float, float], left_eye: Tuple[float, float]) -> np.ndarray:
        """
        Face Alignment: Rotates the image so that left and right eyes are aligned horizontally.
        """
        re_x, re_y = right_eye
        le_x, le_y = left_eye
        
        # Calculate angle of rotation in degrees
        dy = le_y - re_y
        dx = le_x - re_x
        angle = float(np.degrees(np.arctan2(dy, dx)))
        
        # Eyes midpoint
        eye_center = (float((re_x + le_x) / 2.0), float((re_y + le_y) / 2.0))
        
        # Rotation matrix around eye center
        M = cv2.getRotationMatrix2D(eye_center, angle, scale=1.0)
        h, w = img.shape[:2]
        aligned = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC)
        return aligned

    def compute_laplacian_sharpness(self, img_gray: np.ndarray) -> float:
        """Computes variance of Laplacian on grayscale image to evaluate focus/sharpness."""
        if img_gray is None or img_gray.size == 0:
            return 0.0
        return float(cv2.Laplacian(img_gray, cv2.CV_64F).var())

    def preprocess_face_chip(self, face_bgr: np.ndarray) -> Tuple[np.ndarray, float, bool]:
        """
        Preprocessing Pipeline:
        1. Grayscale conversion.
        2. Bilateral noise reduction filter while maintaining facial edge contrast.
        3. CLAHE (Contrast Limited Adaptive Histogram Equalization) for illumination normalization.
        4. Laplacian focus & sharpness variance evaluation.
        Returns: (processed_bgr: np.ndarray, sharpness_score: float, is_sharp: bool)
        """
        if face_bgr is None or face_bgr.size == 0:
            return face_bgr, 0.0, False

        gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
        sharpness = self.compute_laplacian_sharpness(gray)
        is_sharp = sharpness >= MIN_LAPLACIAN_SHARPNESS

        if not ENABLE_PREPROCESSING:
            return face_bgr, sharpness, is_sharp

        # 1. Denoising using Bilateral Filter
        denoised_gray = cv2.bilateralFilter(gray, d=5, sigmaColor=50, sigmaSpace=50)

        # 2. Illumination/Contrast Enhancement with CLAHE
        if ENABLE_CLAHE_ENHANCEMENT:
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced_gray = clahe.apply(denoised_gray)
        else:
            enhanced_gray = denoised_gray

        # Convert back to BGR for 3-channel model compatibility
        processed_bgr = cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2BGR)

        return processed_bgr, sharpness, is_sharp

    def check_liveness(self, face_chip: np.ndarray) -> Tuple[bool, float, str]:
        """
        Liveness Detection / Anti-Spoofing.
        Uses Laplacian texture variance + YCrCb chrominance analysis.
        is_live is determined by liveness_score >= LIVENESS_THRESHOLD (from config).

        RTSP/H.264 cameras compress video — score for real faces is typically 0.3-0.7.
        LIVENESS_THRESHOLD should be 0.10-0.20 for IP cameras.
        """
        if face_chip is None or face_chip.size == 0:
            return False, 0.0, "Empty face chip"

        gray = cv2.cvtColor(face_chip, cv2.COLOR_BGR2GRAY)

        # 1. Texture Variance (Laplacian) — compressed by H.264, naturally lower
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        # 2. Color chrominance in YCrCb — real skin has natural variance
        ycrcb = cv2.cvtColor(face_chip, cv2.COLOR_BGR2YCrCb)
        cr_std = float(np.std(ycrcb[:, :, 1]))
        cb_std = float(np.std(ycrcb[:, :, 2]))

        # Score: weighted combination. Real RTSP face scores ~ 0.30-0.70
        tex_score   = min(laplacian_var / 60.0, 1.0)       # texture (60 = softer norm for RTSP)
        color_score = min((cr_std + cb_std) / 10.0, 1.0)   # chrominance
        liveness_score = float(tex_score * 0.35 + color_score * 0.65)
        liveness_score = float(np.clip(liveness_score, 0.0, 1.0))

        # Use configurable LIVENESS_THRESHOLD — set to 0.10 for RTSP cameras
        is_live = liveness_score >= LIVENESS_THRESHOLD

        reason = "Piel Real Detectada" if is_live else "Posible Pantalla o Foto Impresa"
        return is_live, liveness_score, reason

    def extract_face_embedding(self, face_chip: np.ndarray) -> List[float]:
        """
        Extracts a SOTA 512-dimensional deep facial feature embedding (ArcFace / FaceNet512)
        using DeepFace. Includes robust fallback to OpenCV CLAHE+HOG if DeepFace is initializing.
        """
        df = get_deepface()
        if df is not None:
            try:
                # DeepFace expects BGR image (numpy ndarray)
                results = df.represent(
                    img_path=face_chip,
                    model_name=FACE_MODEL,
                    enforce_detection=False,
                    detector_backend="skip"
                )
                if results and len(results) > 0 and "embedding" in results[0]:
                    emb = results[0]["embedding"]
                    # L2 Normalization
                    vec = np.array(emb, dtype=np.float32)
                    norm = np.linalg.norm(vec)
                    if norm > 0:
                        vec = vec / norm
                    return vec.tolist()
            except Exception as e:
                logger.error(f"DeepFace embedding extraction error ({FACE_MODEL}): {e}")

        # Fallback to normalized HOG feature vector if DeepFace fails
        return self._extract_fallback_hog(face_chip)

    def _extract_fallback_hog(self, face_chip: np.ndarray) -> List[float]:
        """Fallback HOG feature extractor."""
        resized = cv2.resize(face_chip, (120, 120))
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        equalized = clahe.apply(gray)
        gx = cv2.Sobel(equalized, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(equalized, cv2.CV_32F, 0, 1, ksize=3)
        magnitude, angle = cv2.cartToPolar(gx, gy, angleInDegrees=True)
        cell_features = []
        h, w = equalized.shape
        grid_rows, grid_cols = 6, 6
        cell_h, cell_w = h // grid_rows, w // grid_cols
        for r in range(grid_rows):
            for c in range(grid_cols):
                cell_mag = magnitude[r*cell_h:(r+1)*cell_h, c*cell_w:(c+1)*cell_w]
                cell_ang = angle[r*cell_h:(r+1)*cell_h, c*cell_w:(c+1)*cell_w]
                hist, _ = np.histogram(cell_ang, bins=8, range=(0, 360), weights=cell_mag)
                cell_features.extend(hist)
        vector = np.array(cell_features, dtype=np.float32)
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
        return vector.tolist()

    def calculate_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculates Cosine Similarity between two feature vectors."""
        if not vec1 or not vec2:
            return 0.0
        v1 = np.array(vec1, dtype=np.float32)
        v2 = np.array(vec2, dtype=np.float32)
        if len(v1) != len(v2):
            return 0.0
        dot = np.dot(v1, v2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(dot / (norm1 * norm2))

    def detect_faces(self, img: np.ndarray) -> List[Dict]:
        """
        Detects faces using YuNet (with landmarks) or Haar Cascade fallback.
        Returns a list of dicts: {'box': (x,y,w,h), 'landmarks': (right_eye, left_eye) or None}
        """
        if img is None or not isinstance(img, np.ndarray) or img.size == 0 or len(img.shape) < 2:
            return []

        img_h, img_w = img.shape[:2]
        if img_h < 10 or img_w < 10:
            return []

        detected = []

        if self.yunet_detector is not None:
            try:
                with self._yunet_lock:
                    self.yunet_detector.setInputSize((img_w, img_h))
                    _, faces = self.yunet_detector.detect(img)
                    if faces is not None:
                        for f in faces:
                            box = (int(f[0]), int(f[1]), int(f[2]), int(f[3]))
                            right_eye = (float(f[4]), float(f[5]))
                            left_eye = (float(f[6]), float(f[7]))
                            score = float(f[14])
                            if score >= 0.5:
                                detected.append({
                                    "box": box,
                                    "landmarks": (right_eye, left_eye),
                                    "score": score
                                })
            except Exception as e:
                logger.warning(f"YuNet detection exception: {e}. Fallback to Cascade.")

        # Fallback to Haar Cascade if YuNet found nothing or failed
        if not detected:
            try:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                rects = self.face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
                )
                for (x, y, w, h) in rects:
                    detected.append({
                        "box": (int(x), int(y), int(w), int(h)),
                        "landmarks": None,
                        "score": 0.8
                    })
            except Exception as e:
                logger.error(f"Haar Cascade detection error: {e}")

        return detected


    def detect_and_recognize(self, frame_base64: str, db: Session) -> Dict:
        """
        Processes camera frame:
        1. YuNet/Cascade modern face & landmark detection.
        2. Face alignment by eye rotation.
        3. Anti-Spoofing (Liveness detection).
        4. ArcFace/FaceNet512 deep feature embedding extraction.
        5. SQLite comparison & hardware lock unlock.
        """
        img = self.base64_to_image(frame_base64)
        if img is None:
            return {"error": "Invalid image payload", "faces": []}

        img_h, img_w = img.shape[:2]
        faces_detected = self.detect_faces(img)

        # Fetch registered users with face encodings
        registered_users = db.query(User).filter(User.face_encoding.isnot(None)).all()
        
        results = []
        now_ts = time.time()
        door_unlocked_event = False
        recognized_name = None

        for face_info in faces_detected:
            x, y, w, h = face_info["box"]
            landmarks = face_info.get("landmarks")

            # Expand 15% bounding box margin
            pad_w = int(w * 0.15)
            pad_h = int(h * 0.15)
            x1 = max(0, x - pad_w)
            y1 = max(0, y - pad_h)
            x2 = min(img_w, x + w + pad_w)
            y2 = min(img_h, y + h + pad_h)

            face_chip = img[y1:y2, x1:x2]

            # 1. Face Alignment (if landmarks available)
            if landmarks:
                right_eye, left_eye = landmarks
                aligned_full = self.align_face(img, right_eye, left_eye)
                face_chip = aligned_full[y1:y2, x1:x2]

            if face_chip.size == 0:
                continue

            # 2. Image Preprocessing & Laplacian Blur Filter Check
            processed_chip, laplacian_score, is_sharp = self.preprocess_face_chip(face_chip)
            if not is_sharp:
                logger.warning(f"Fotograma borroso descartado: Laplacian score={laplacian_score:.1f} < {MIN_LAPLACIAN_SHARPNESS}")
                results.append({
                    "box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
                    "name": "FOTOGRAMA BORROSO",
                    "status": "LOW_QUALITY_BLUR",
                    "confidence": round(laplacian_score, 1),
                    "laplacian_score": round(laplacian_score, 1)
                })
                continue

            # 3. Liveness Detection / Anti-Spoofing Check using preprocessed chip
            is_live, liveness_score, liveness_reason = self.check_liveness(processed_chip)

            
            if ENABLE_LIVENESS_DETECTION and not is_live:
                # Spoof detected! Deny access and log warning
                logger.warning(f"Anti-spoofing triggered! Score={liveness_score:.2f}, Reason={liveness_reason}")
                
                last_logged = last_log_times.get("SPOOF_ATTEMPT", 0)
                if (now_ts - last_logged) > COOLDOWN_SECONDS:
                    last_log_times["SPOOF_ATTEMPT"] = now_ts
                    snap_filename = f"snap_spoof_{uuid.uuid4().hex[:8]}.jpg"
                    snap_path = SNAPSHOTS_DIR / snap_filename
                    cv2.imwrite(str(snap_path), img)

                    log = AccessLog(
                        user_name="SUPLANTACIÓN (Foto/Pantalla)",
                        access_type="FACE",
                        event_type="DENIED_SPOOF",
                        confidence=liveness_score,
                        snapshot_path=f"/snapshots/{snap_filename}"
                    )
                    db.add(log)
                    db.commit()

                results.append({
                    "box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
                    "name": "FOTO/PANTALLA DETECTADA",
                    "status": "DENIED_SPOOF",
                    "confidence": round(liveness_score * 100, 1)
                })
                continue

            # 4. Deep Learning Embedding Extraction (ArcFace / FaceNet512)
            current_embedding = self.extract_face_embedding(processed_chip)

            best_match_user: Optional[User] = None
            best_similarity = 0.0

            for user in registered_users:
                user_vec = user.get_encoding()
                if user_vec:
                    similarity = self.calculate_similarity(current_embedding, user_vec)
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_match_user = user

            # 4. Threshold decision
            if best_match_user and best_similarity >= FACE_SIMILARITY_THRESHOLD:
                name = best_match_user.name
                status = "AUTHORIZED"
                confidence = round(best_similarity * 100, 1)

                # Determine ENTRY vs EXIT based on last seen state
                last_event = user_last_event_type.get(name, "EXIT")
                event_type = "ENTRY" if last_event == "EXIT" else "EXIT"

                # Check cooldown to log event & unlock hardware
                last_logged = last_log_times.get(name, 0)
                if (now_ts - last_logged) > COOLDOWN_SECONDS:
                    last_log_times[name] = now_ts
                    user_last_event_type[name] = event_type
                    
                    # Save snapshot image
                    snap_filename = f"snap_{uuid.uuid4().hex[:8]}.jpg"
                    snap_path = SNAPSHOTS_DIR / snap_filename
                    cv2.imwrite(str(snap_path), img)

                    # Create Access Log
                    log = AccessLog(
                        user_name=name,
                        access_type="FACE",
                        event_type=event_type,
                        confidence=best_similarity,
                        snapshot_path=f"/snapshots/{snap_filename}"
                    )
                    db.add(log)
                    db.commit()

                    # Trigger mechanical door unlock & green light!
                    hardware_system.unlock_door(duration_seconds=5)
                    door_unlocked_event = True
                    recognized_name = name

            else:
                name = "Desconocido"
                status = "UNKNOWN"
                confidence = round(best_similarity * 100, 1) if best_match_user else 0.0

                # Cooldown for logging unknown persons
                last_logged = last_log_times.get("UNKNOWN", 0)
                if (now_ts - last_logged) > COOLDOWN_SECONDS:
                    last_log_times["UNKNOWN"] = now_ts

                    snap_filename = f"snap_unk_{uuid.uuid4().hex[:8]}.jpg"
                    snap_path = SNAPSHOTS_DIR / snap_filename
                    cv2.imwrite(str(snap_path), img)

                    log = AccessLog(
                        user_name="DESCONOCIDO",
                        access_type="FACE",
                        event_type="DENIED",
                        confidence=confidence / 100.0,
                        snapshot_path=f"/snapshots/{snap_filename}"
                    )
                    db.add(log)
                    db.commit()

            results.append({
                "box": {"x": int(x), "y": int(y), "w": int(w), "h": int(h)},
                "name": name,
                "status": status,
                "confidence": confidence
            })

        return {
            "faces": results,
            "door_unlocked": door_unlocked_event,
            "recognized_name": recognized_name,
            "lock_status": hardware_system.lock_status
        }

face_engine = FaceEngine()
