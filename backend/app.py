import os
import uuid
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.database import (
    init_db, get_db, User, AccessLog, Passcode, EventsLog,
    log_event, query_events, cleanup_old_events
)
from backend.face_engine import face_engine, get_deepface
from backend.camera import camera_system
from backend.passcode_engine import create_guest_passcode, verify_and_use_pin
from backend.hardware_controller import hardware_system
from backend.main import execute_access_control_flow
# Assistant removed to reduce resource usage

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Smart Door Access Control & AI Assistant API")

@app.on_event("startup")
def startup_event():
    """Pre-warms DB tables, DeepFace model, and starts RTSP background reader if needed."""
    init_db()
    get_deepface()
    # Auto-start persistent RTSP reader if IP camera is the default source
    if camera_system.active_source != "WEBCAM":
        import threading
        t = threading.Thread(target=camera_system._start_reader_with_autodiscover, daemon=True)
        t.start()
        logger.info(f"Startup: iniciando RTSPReader para {camera_system.active_source}")

BASE_DIR = Path(__file__).resolve().parent.parent

SNAPSHOTS_DIR = BASE_DIR / "backend" / "snapshots"
FACES_DIR = BASE_DIR / "backend" / "faces"
FRONTEND_DIR = BASE_DIR / "frontend"

SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
FACES_DIR.mkdir(parents=True, exist_ok=True)

# Constantes del sistema
LOG_RETENTION_DAYS = 30

# Enable CORS for Mobile devices on same local network
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Database tables
init_db()


# Mount Static assets
frontend_dir = BASE_DIR / "frontend"
app.mount("/snapshots", StaticFiles(directory=str(SNAPSHOTS_DIR)), name="snapshots")
app.mount("/faces", StaticFiles(directory=str(FACES_DIR)), name="faces")

# Pydantic Request Schemas
class FramePayload(BaseModel):
    image: Optional[str] = None  # Base64 string from webcam/mobile camera

class CameraSelectPayload(BaseModel):
    source: str
    ip: Optional[str] = None
    user: Optional[str] = None
    password: Optional[str] = None
    custom_url: Optional[str] = None
    stream_path: Optional[str] = None  # e.g. /stream1, /stream2 for Mercusys

class PinVerifyPayload(BaseModel):
    pin: str

class PasscodeCreatePayload(BaseModel):
    guest_name: str
    duration_hours: float = 4.0
    custom_pin: Optional[str] = None

class UserUpdatePayload(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    image: Optional[str] = None

class ChatPayload(BaseModel):
    message: str

# API Routes

@app.get("/api/camera/sources")
def get_camera_sources():
    """Returns available camera sources, active selection, and IP camera status."""
    return camera_system.get_camera_info()

@app.post("/api/camera/select")
def select_active_camera(payload: CameraSelectPayload):
    """Sets active camera source (WEBCAM, MERCUSYS, EZVIZ, CUSTOM) and updates parameters."""
    res = camera_system.set_active_source(
        source=payload.source,
        custom_url=payload.custom_url,
        ip=payload.ip,
        user=payload.user,
        password=payload.password,
        stream_path=payload.stream_path
    )
    return {"status": "SUCCESS", "camera": res}

@app.get("/api/camera/stream")
def stream_video_feed():
    """MJPEG multipart stream for IP cameras."""
    return StreamingResponse(
        camera_system.generate_mjpeg_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-cache, no-store", "Pragma": "no-cache"}
    )

@app.get("/api/camera/frame")
def get_single_frame():
    """
    Returns a single JPEG frame from the active camera buffer.
    Lightweight alternative to MJPEG — JS polls this at 100-200ms intervals.
    No blocking: returns instantly from background reader buffer.
    """
    import cv2, base64, numpy as np
    frame = None

    if camera_system.active_source != "WEBCAM":
        frame = camera_system._reader.get_frame()

    if frame is None:
        # Status image while connecting
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        img[:] = (20, 15, 30)
        msg = camera_system._reader.error or "Conectando camara IP..."
        cv2.putText(img, "Conectando...", (30, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 180, 255), 2)
        cv2.putText(img, msg[:60], (30, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 160, 160), 1)
        frame = img

    ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    if not ret:
        raise HTTPException(status_code=500, detail="Error encoding frame")

    from fastapi.responses import Response
    return Response(
        content=buf.tobytes(),
        media_type="image/jpeg",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"}
    )


@app.get("/api/camera/snapshot")
def get_camera_snapshot():
    """Captures a snapshot frame from the currently active selected camera."""
    success, rel_path, source_used, err_msg = camera_system.capture_snapshot()
    if not success:
        raise HTTPException(status_code=500, detail=f"Error al capturar fotograma: {err_msg}")
    
    # Read snapshot file and return as base64 for modal preview compatibility
    import base64
    full_path = BASE_DIR / rel_path.lstrip("/")
    if full_path.exists():
        with open(full_path, "rb") as f:
            b64_data = base64.b64encode(f.read()).decode("utf-8")
        return {
            "status": "SUCCESS",
            "snapshot_path": rel_path,
            "source_used": source_used,
            "image": f"data:image/jpeg;base64,{b64_data}"
        }
    return {"status": "SUCCESS", "snapshot_path": rel_path, "source_used": source_used}

@app.post("/api/recognize")
def recognize_face_endpoint(payload: FramePayload, db: Session = Depends(get_db)):
    """Receives camera frame, performs face recognition & triggers hardware lock if valid."""
    import base64
    frame_b64 = payload.image

    # If no frame from browser and RTSP camera active, read instantly from background buffer
    if not frame_b64 and camera_system.active_source != "WEBCAM":
        frame = camera_system._reader.get_frame()  # instant, no blocking
        if frame is not None:
            import cv2
            _, buf = cv2.imencode(".jpg", frame)
            frame_b64 = base64.b64encode(buf.tobytes()).decode("utf-8")

    if not frame_b64:
        return {"error": "Sin fotograma disponible (RTSP aún conectando)", "faces": []}

    result = face_engine.detect_and_recognize(frame_b64, db)
    return result


@app.post("/api/register-face")
async def register_user_face(
    name: str = Form(...),
    role: str = Form("Residente"),
    image: str = Form(...),  # Base64 image
    db: Session = Depends(get_db)
):
    """Registers a new user face into the database using YuNet alignment & Deep Learning (ArcFace/FaceNet512)."""
    import cv2
    img = face_engine.base64_to_image(image)
    if img is None:
        raise HTTPException(status_code=400, detail="Imagen inválida")

    img_h, img_w = img.shape[:2]
    faces_detected = face_engine.detect_faces(img)

    if faces_detected:
        # Select largest face
        faces_detected = sorted(faces_detected, key=lambda f: f["box"][2] * f["box"][3], reverse=True)
        top_face = faces_detected[0]
        x, y, w, h = top_face["box"]
        landmarks = top_face.get("landmarks")

        pad_w = int(w * 0.15)
        pad_h = int(h * 0.15)
        x1 = max(0, x - pad_w)
        y1 = max(0, y - pad_h)
        x2 = min(img_w, x + w + pad_w)
        y2 = min(img_h, y + h + pad_h)

        if landmarks:
            aligned_full = face_engine.align_face(img, landmarks[0], landmarks[1])
            face_chip = aligned_full[y1:y2, x1:x2]
        else:
            face_chip = img[y1:y2, x1:x2]
    else:
        face_chip = img

    if face_chip is None or face_chip.size == 0:
        face_chip = img

    # Extract facial embedding from cropped/aligned face chip
    embedding = face_engine.extract_face_embedding(face_chip)
    if not embedding:
        raise HTTPException(status_code=400, detail="No se pudo procesar el rostro")

    user = User(name=name, role=role)
    user.set_encoding(embedding)

    # Save reference photo with unique UUID suffix to prevent browser cache collision
    photo_uid = uuid.uuid4().hex[:8]
    safe_name = "".join(c if c.isalnum() else "_" for c in name.lower())
    photo_filename = f"user_{safe_name}_{photo_uid}.jpg"
    photo_path = FACES_DIR / photo_filename
    cv2.imwrite(str(photo_path), face_chip)
    user.photo_path = f"/faces/{photo_filename}"

    db.add(user)
    db.commit()
    db.refresh(user)

    return {"status": "SUCCESS", "user_id": user.id, "name": user.name}

@app.post("/api/reindex-faces")
def reindex_all_user_faces(db: Session = Depends(get_db)):
    """Recomputes ArcFace/FaceNet512 512D face encodings for all registered users using stored photos."""
    import cv2
    users = db.query(User).all()
    updated_count = 0
    for user in users:
        if user.photo_path:
            rel_path = user.photo_path.lstrip("/faces/")
            local_photo = FACES_DIR / rel_path
            if local_photo.exists():
                img = cv2.imread(str(local_photo))
                if img is not None:
                    emb = face_engine.extract_face_embedding(img)
                    if emb:
                        user.set_encoding(emb)
                        updated_count += 1
    db.commit()
    return {"status": "SUCCESS", "reindexed_users": updated_count}

@app.get("/api/users")
def list_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [{"id": u.id, "name": u.name, "role": u.role, "registered_at": u.registered_at, "photo_path": u.photo_path} for u in users]

@app.put("/api/users/{user_id}")
def update_user(user_id: int, payload: UserUpdatePayload, db: Session = Depends(get_db)):
    """Updates user information (name, role, or photo) and re-extracts face embedding if photo changed."""
    import cv2
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if payload.name:
        user.name = payload.name
    if payload.role:
        user.role = payload.role

    if payload.image:
        img = face_engine.base64_to_image(payload.image)
        if img is None:
            raise HTTPException(status_code=400, detail="Imagen inválida")

        img_h, img_w = img.shape[:2]
        faces_detected = face_engine.detect_faces(img)

        if faces_detected:
            faces_detected = sorted(faces_detected, key=lambda f: f["box"][2] * f["box"][3], reverse=True)
            top_face = faces_detected[0]
            x, y, w, h = top_face["box"]
            landmarks = top_face.get("landmarks")

            pad_w = int(w * 0.15)
            pad_h = int(h * 0.15)
            x1 = max(0, x - pad_w)
            y1 = max(0, y - pad_h)
            x2 = min(img_w, x + w + pad_w)
            y2 = min(img_h, y + h + pad_h)

            if landmarks:
                aligned_full = face_engine.align_face(img, landmarks[0], landmarks[1])
                face_chip = aligned_full[y1:y2, x1:x2]
            else:
                face_chip = img[y1:y2, x1:x2]
        else:
            face_chip = img

        if face_chip is None or face_chip.size == 0:
            face_chip = img

        embedding = face_engine.extract_face_embedding(face_chip)
        if not embedding:
            raise HTTPException(status_code=400, detail="No se pudo procesar el rostro")

        # Delete old photo file from disk if it exists
        if user.photo_path:
            old_rel = user.photo_path.lstrip("/faces/")
            old_file = FACES_DIR / old_rel
            if old_file.exists():
                try:
                    old_file.unlink()
                except Exception:
                    pass

        # Save new photo file with unique UUID
        photo_uid = uuid.uuid4().hex[:8]
        safe_name = "".join(c if c.isalnum() else "_" for c in (user.name or "user").lower())
        photo_filename = f"user_{safe_name}_{photo_uid}.jpg"
        photo_path = FACES_DIR / photo_filename
        cv2.imwrite(str(photo_path), face_chip)
        user.photo_path = f"/faces/{photo_filename}"
        user.set_encoding(embedding)

    db.commit()
    db.refresh(user)
    return {"status": "SUCCESS", "user_id": user.id, "name": user.name, "role": user.role, "photo_path": user.photo_path}

@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    # Physical cleanup of reference photo file
    if user.photo_path:
        old_rel = user.photo_path.lstrip("/faces/")
        old_file = FACES_DIR / old_rel
        if old_file.exists():
            try:
                old_file.unlink()
            except Exception:
                pass

    db.delete(user)
    db.commit()
    return {"status": "SUCCESS", "message": f"Usuario {user.name} eliminado"}

@app.post("/api/passcodes")
def create_passcode_endpoint(payload: PasscodeCreatePayload, db: Session = Depends(get_db)):
    """Creates a temporary passcode for a guest."""
    passcode = create_guest_passcode(
        db, 
        guest_name=payload.guest_name, 
        duration_hours=payload.duration_hours,
        custom_pin=payload.custom_pin
    )
    return {
        "status": "SUCCESS",
        "guest_name": passcode.guest_name,
        "pin_code": passcode.pin_code,
        "valid_until": passcode.valid_until
    }

@app.get("/api/passcodes")
def list_passcodes(db: Session = Depends(get_db)):
    passcodes = db.query(Passcode).order_by(Passcode.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "guest_name": p.guest_name,
            "pin_code": p.pin_code,
            "valid_until": p.valid_until,
            "is_active": p.is_active and p.valid_until > p.valid_from,
            "usage_count": p.usage_count
        } for p in passcodes
    ]

@app.delete("/api/passcodes/{passcode_id}")
def delete_passcode_endpoint(passcode_id: int, db: Session = Depends(get_db)):
    """Deletes or revokes a temporary guest passcode."""
    passcode = db.query(Passcode).filter(Passcode.id == passcode_id).first()
    if not passcode:
        raise HTTPException(status_code=404, detail="Clave temporal no encontrada")
    db.delete(passcode)
    db.commit()
    return {"status": "SUCCESS", "message": f"Clave de {passcode.guest_name} revocada"}

@app.post("/api/verify-pin")
def verify_pin_endpoint(payload: PinVerifyPayload, db: Session = Depends(get_db)):
    """Validates entered numeric PIN code from guest keypad and triggers door unlock + snapshot."""
    is_valid, msg, guest_name = verify_and_use_pin(db, payload.pin)
    if not is_valid:
        log_event(db, event_type="UNKNOWN_ACCESS", actor_id=f"PIN_INVALID", status="FAILED", details={"msg": msg})
        raise HTTPException(status_code=400, detail=msg)
    
    # Trigger full orchestrator flow (solenoid/servo unlock + camera snapshot + SQLite events log)
    orchestration_res = execute_access_control_flow(
        event_type="SERVO_TRIGGER",
        actor_id=f"PIN_{guest_name}",
        duration_seconds=5,
        details={"pin_msg": msg, "guest_name": guest_name}
    )
    return {
        "status": "SUCCESS",
        "message": msg,
        "guest_name": guest_name,
        "door_unlocked": True,
        "snapshot_path": orchestration_res.get("snapshot_path")
    }

@app.get("/api/logs")
def get_access_logs(
    limit: int = 100,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Optimized fast query endpoint using B-Tree indexes on timestamp and (event_type, status).
    Returns events from the new events_log table with backwards compatibility mapping.
    """
    events = query_events(db, limit=limit, event_type=event_type, status=status, search=search)
    
    # Fallback to legacy AccessLog if events_log is empty
    if not events:
        query = db.query(AccessLog)
        if event_type and event_type != "ALL":
            query = query.filter(AccessLog.event_type == event_type)
        if search:
            query = query.filter(AccessLog.user_name.ilike(f"%{search}%"))
        legacy_logs = query.order_by(AccessLog.timestamp.desc()).limit(limit).all()
        return [
            {
                "id": l.id,
                "user_name": l.user_name,
                "actor_id": l.user_name,
                "access_type": l.access_type,
                "event_type": l.event_type,
                "status": "SUCCESS",
                "timestamp": l.timestamp.strftime("%d/%m/%Y %H:%M:%S"),
                "confidence": round(l.confidence * 100, 1),
                "snapshot_path": l.snapshot_path
            } for l in legacy_logs
        ]

    return [
        {
            "id": e.id,
            "user_name": e.actor_id,
            "actor_id": e.actor_id,
            "access_type": "FACE" if "FACE" in e.event_type else ("PIN" if "PIN" in e.actor_id else "SYSTEM"),
            "event_type": e.event_type,
            "status": e.status,
            "timestamp": e.timestamp.strftime("%d/%m/%Y %H:%M:%S"),
            "snapshot_path": e.snapshot_path,
            "details": e.details
        } for e in events
    ]

@app.get("/api/events")
def get_events_log(
    limit: int = 100,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    actor_id: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Direct query endpoint for SQLite events_log table."""
    events = query_events(db, limit=limit, event_type=event_type, status=status, actor_id=actor_id, search=search)
    return [
        {
            "id": e.id,
            "timestamp": e.timestamp.isoformat(),
            "event_type": e.event_type,
            "actor_id": e.actor_id,
            "status": e.status,
            "snapshot_path": e.snapshot_path,
            "details": e.details
        } for e in events
    ]

@app.post("/api/logs/cleanup")
def cleanup_old_access_logs(days: int = LOG_RETENTION_DAYS, db: Session = Depends(get_db)):
    """Deletes access logs and event logs older than retention period (default 30 days)."""
    deleted_events = cleanup_old_events(db, days=days)
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    deleted_legacy = db.query(AccessLog).filter(AccessLog.timestamp < cutoff_date).delete()
    db.commit()
    return {"status": "SUCCESS", "deleted_events": deleted_events, "deleted_legacy_logs": deleted_legacy, "retention_days": days}

@app.post("/api/assistant")
def chat_assistant_endpoint(payload: ChatPayload):
    """Assistant disabled to reduce resource usage."""
    return {"response": "Asistente deshabilitado para optimizar recursos del sistema."}

@app.post("/api/hardware/unlock")
def trigger_manual_unlock():
    """Manually unlock the mechanical door from app UI and capture snapshot + log event."""
    res = execute_access_control_flow(
        event_type="SOLENOID_UNLOCK",
        actor_id="MANUAL_UI",
        duration_seconds=5,
        details={"source": "WEB_UI_BUTTON"}
    )
    return res

@app.get("/api/hardware/status")
def get_hardware_status():
    return hardware_system.get_status()

# Serve Frontend Index App

if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
