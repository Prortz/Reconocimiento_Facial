import time
import logging
from typing import Optional, Dict, Any
from backend.database import init_db, SessionLocal, log_event, query_events
from backend.hardware_controller import hardware_system
from backend.camera import camera_system

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("AccessControlOrchestrator")

def execute_access_control_flow(
    event_type: str,
    actor_id: str,
    duration_seconds: int = 5,
    details: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main orchestration flow:
    1. Triggers hardware actuators (Solenoid unlock / Servo movement).
    2. Triggers instant image snapshot from EZVIZ IP camera (or local webcam fallback).
    3. Writes an enriched, indexed diagnostic log into SQLite events_log.
    4. Handles exceptions gracefully to ensure high availability and responsiveness.
    """
    init_db()
    db = SessionLocal()

    if details is None:
        details = {}

    start_time = time.time()
    hardware_res = None
    snapshot_success = False
    snapshot_path = None
    camera_source = "NONE"
    camera_error = ""

    try:
        logger.info(f"[ORCHESTRATOR] Iniciando flujo para evento={event_type}, actor={actor_id}")

        # 1. Trigger Actuator / Lock Hardware
        try:
            hardware_res = hardware_system.unlock_door(duration_seconds=duration_seconds)
            details["hardware_response"] = hardware_res
            hardware_status = "SUCCESS" if hardware_res and hardware_res.get("status") == "UNLOCKED" else "FAILED"
        except Exception as hw_err:
            logger.error(f"[ORCHESTRATOR] Error activando actuador: {hw_err}")
            hardware_res = {"error": str(hw_err)}
            details["hardware_error"] = str(hw_err)
            hardware_status = "ERROR"

        # 2. Capture Camera Snapshot (EZVIZ RTSP with Local Webcam Fallback)
        try:
            snapshot_success, snapshot_path, camera_source, camera_error = camera_system.capture_snapshot()
            details["camera_source"] = camera_source
            if camera_error:
                details["camera_error"] = camera_error
        except Exception as cam_err:
            logger.error(f"[ORCHESTRATOR] Excepción en módulo de cámara: {cam_err}")
            snapshot_success = False
            camera_error = str(cam_err)
            details["camera_error"] = camera_error

        # Determine overall operation status
        if hardware_status == "ERROR" or (not snapshot_success and camera_source == "NONE"):
            overall_status = "ERROR" if hardware_status == "ERROR" else "SUCCESS"
        else:
            overall_status = "SUCCESS"

        details["elapsed_seconds"] = round(time.time() - start_time, 3)

        # 3. Save Enriched Event Log into SQLite
        log_entry = log_event(
            db=db,
            event_type=event_type,
            actor_id=actor_id,
            status=overall_status,
            snapshot_path=snapshot_path,
            details=details
        )

        logger.info(f"[ORCHESTRATOR] Evento registrado ID={log_entry.id}, status={overall_status}, snap={snapshot_path}")

        return {
            "event_id": log_entry.id,
            "event_type": event_type,
            "actor_id": actor_id,
            "status": overall_status,
            "snapshot_path": snapshot_path,
            "camera_source": camera_source,
            "hardware_result": hardware_res,
            "details": details
        }

    except Exception as fatal_err:
        logger.critical(f"[ORCHESTRATOR] Error fatal no controlado: {fatal_err}")
        try:
            log_event(
                db=db,
                event_type=event_type,
                actor_id=actor_id,
                status="ERROR",
                snapshot_path=None,
                details={"fatal_error": str(fatal_err)}
            )
        except Exception:
            pass
        return {
            "event_type": event_type,
            "actor_id": actor_id,
            "status": "ERROR",
            "error": str(fatal_err)
        }
    finally:
        db.close()

if __name__ == "__main__":
    print("--- PRUEBA DEL ORQUESTRADOR PRINCIPAL DE CONTROL DE ACCESO ---")
    res = execute_access_control_flow(
        event_type="SOLENOID_UNLOCK",
        actor_id="TEST_USER_MANUAL",
        duration_seconds=3,
        details={"trigger_source": "CLI_TEST"}
    )
    print("Resultado:", res)
