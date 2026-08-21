import pytest
import os
import uuid
from pathlib import Path
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, User, AccessLog, Passcode
from backend.config import FACES_DIR, LOG_RETENTION_DAYS

def setup_test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()

def test_user_file_cleanup():
    db = setup_test_db()
    # Create test dummy photo file in FACES_DIR
    dummy_filename = f"test_user_{uuid.uuid4().hex[:6]}.jpg"
    dummy_path = FACES_DIR / dummy_filename
    dummy_path.write_bytes(b"dummy image data")

    user = User(name="Usuario Pruebas File", role="Residente", photo_path=f"/faces/{dummy_filename}")
    db.add(user)
    db.commit()

    assert dummy_path.exists() is True

    # Simulate deletion logic from backend app.py
    if user.photo_path:
        old_rel = user.photo_path.lstrip("/faces/")
        old_file = FACES_DIR / old_rel
        if old_file.exists():
            old_file.unlink()

    db.delete(user)
    db.commit()

    assert dummy_path.exists() is False

def test_passcode_revocation():
    db = setup_test_db()
    p = Passcode(guest_name="Visita Cancelada", pin_code="123456", valid_until=datetime.utcnow() + timedelta(hours=2))
    db.add(p)
    db.commit()

    p_id = p.id
    assert db.query(Passcode).filter(Passcode.id == p_id).first() is not None

    # Revoke/Delete passcode
    db.delete(p)
    db.commit()

    assert db.query(Passcode).filter(Passcode.id == p_id).first() is None

def test_access_log_filtering_and_cleanup():
    db = setup_test_db()

    now = datetime.utcnow()
    old_date = now - timedelta(days=40)

    # Recent log
    log1 = AccessLog(user_name="Juan Perez", access_type="FACE", event_type="ENTRY", timestamp=now)
    # Old log past retention period
    log2 = AccessLog(user_name="Desconocido", access_type="FACE", event_type="DENIED", timestamp=old_date)

    db.add_all([log1, log2])
    db.commit()

    # Filter query test
    entries = db.query(AccessLog).filter(AccessLog.event_type == "ENTRY").all()
    assert len(entries) == 1
    assert entries[0].user_name == "Juan Perez"

    # Cleanup query test (older than 30 days)
    cutoff = datetime.utcnow() - timedelta(days=LOG_RETENTION_DAYS)
    deleted = db.query(AccessLog).filter(AccessLog.timestamp < cutoff).delete()
    db.commit()

    assert deleted == 1
    remaining = db.query(AccessLog).all()
    assert len(remaining) == 1
    assert remaining[0].user_name == "Juan Perez"
