import cv2
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional, Any
from backend.config import (
    SNAPSHOTS_DIR, RTSP_URL, RTSP_TIMEOUT_SECONDS,
    ENABLE_FALLBACK_LOCAL_CAM, LOCAL_CAM_INDEX
)

logger = logging.getLogger("CameraModule")

class CameraManager:
    """
    Manages RTSP stream captures from EZVIZ IP camera with automatic fallback to local webcam.
    Executes frame capture safely with timeout handling to prevent main thread freezing.
    """
    def __init__(self):
        self.snapshots_dir = Path(SNAPSHOTS_DIR)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def get_rtsp_url(self) -> str:
        return RTSP_URL

    def _capture_from_rtsp(self, timeout_seconds: float = RTSP_TIMEOUT_SECONDS) -> Tuple[bool, Optional[Any], str]:
        """Attempts to open RTSP stream and grab a single video frame within timeout."""
        rtsp_url = self.get_rtsp_url()
        logger.info(f"Conectando a cámara IP EZVIZ vía RTSP ({rtsp_url})...")
        
        captured_frame = [None]
        error_msg = [""]

        def _worker():
            try:
                # Set OpenCV environment variables for fast RTSP connection
                cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
                if not cap.isOpened():
                    error_msg[0] = "No se pudo abrir el stream RTSP de la cámara IP EZVIZ"
                    return

                # Read frame
                ret, frame = cap.read()
                cap.release()
                if ret and frame is not None and frame.size > 0:
                    captured_frame[0] = frame
                else:
                    error_msg[0] = "Stream RTSP abierto pero no se recibió ningún fotograma"
            except Exception as e:
                error_msg[0] = f"Error en captura RTSP: {e}"

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()
        thread.join(timeout=timeout_seconds)

        if thread.is_alive():
            error_msg[0] = f"Timeout al conectar a la cámara IP RTSP ({timeout_seconds}s)"
            logger.warning(error_msg[0])
            return False, None, error_msg[0]

        if captured_frame[0] is not None:
            return True, captured_frame[0], ""
        
        return False, None, error_msg[0]

    def _capture_from_local_cam(self, cam_index: int = LOCAL_CAM_INDEX) -> Tuple[bool, Optional[Any], str]:
        """Fallback method: Captures a frame from local laptop/USB webcam."""
        logger.info(f"Ejecutando Fallback: Intentando captura desde cámara web local (index={cam_index})...")
        try:
            cap = cv2.VideoCapture(cam_index)
            if not cap.isOpened():
                return False, None, f"No se pudo abrir la cámara web local index {cam_index}"
            
            # Allow camera auto-exposure warm-up (1-2 frame read)
            for _ in range(2):
                ret, frame = cap.read()

            cap.release()
            if ret and frame is not None and frame.size > 0:
                return True, frame, ""
            return False, None, "Fotograma vacío desde la cámara web local"
        except Exception as e:
            return False, None, f"Error en cámara web local: {e}"

    def capture_snapshot(self, timeout_seconds: float = RTSP_TIMEOUT_SECONDS) -> Tuple[bool, Optional[str], str, str]:
        """
        Captures snapshot from EZVIZ RTSP camera with fallback to local laptop webcam.
        Returns: (success: bool, relative_snapshot_path: Optional[str], source_used: str, error_message: str)
        """
        with self._lock:
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"snap_{timestamp_str}.jpg"
            save_path = self.snapshots_dir / filename
            rel_path = f"/snapshots/{filename}"

            # 1. Attempt EZVIZ RTSP Camera Capture
            success_rtsp, frame, err_rtsp = self._capture_from_rtsp(timeout_seconds=timeout_seconds)
            if success_rtsp and frame is not None:
                cv2.imwrite(str(save_path), frame)
                logger.info(f"Fotograma guardado exitosamente desde cámara IP EZVIZ en {save_path}")
                return True, rel_path, "EZVIZ_RTSP", ""

            logger.warning(f"Fallo captura de cámara IP EZVIZ: '{err_rtsp}'. Activando Fallback a cámara local.")

            # 2. Attempt Fallback Local Webcam Capture if enabled
            if ENABLE_FALLBACK_LOCAL_CAM:
                success_local, frame_local, err_local = self._capture_from_local_cam(cam_index=LOCAL_CAM_INDEX)
                if success_local and frame_local is not None:
                    cv2.imwrite(str(save_path), frame_local)
                    logger.info(f"Fotograma guardado exitosamente vía Fallback desde cámara local en {save_path}")
                    return True, rel_path, "LOCAL_WEBCAM", ""
                
                final_err = f"RTSP err: [{err_rtsp}] | Local Cam err: [{err_local}]"
            else:
                final_err = f"RTSP err: [{err_rtsp}] (Fallback local deshabilitado)"

            logger.error(f"Error crítico en captura de fotograma: {final_err}")
            return False, None, "NONE", final_err

    def capture_snapshot_async(self, callback=None, timeout_seconds: float = RTSP_TIMEOUT_SECONDS):
        """Runs capture_snapshot in a background thread so the main thread never blocks."""
        def _runner():
            res = self.capture_snapshot(timeout_seconds=timeout_seconds)
            if callback:
                callback(*res)

        thread = threading.Thread(target=_runner, daemon=True)
        thread.start()
        return thread

camera_system = CameraManager()
