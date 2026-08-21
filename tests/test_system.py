import pytest
import os
import json
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database import Base, User, Passcode, AccessLog
from backend.passcode_engine import create_guest_passcode, verify_and_use_pin
from backend.hardware_controller import hardware_system
from backend.face_engine import face_engine

def setup_test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()

def test_database_and_passcodes():
    db = setup_test_db()

    # Create user
    user = User(name="Carlos Test", role="Residente")
    user.set_encoding([0.1] * 512)
    db.add(user)
    db.commit()

    assert user.id is not None
    assert len(user.get_encoding()) == 512

    # Create guest passcode
    passcode = create_guest_passcode(db, guest_name="Visitante Pedro", duration_hours=2.0)
    assert passcode.id is not None
    assert len(passcode.pin_code) == 6

    # Verify PIN
    is_valid, msg, guest = verify_and_use_pin(db, passcode.pin_code)
    assert is_valid is True
    assert guest == "Visitante Pedro"

    # Test expired PIN
    expired_passcode = create_guest_passcode(db, guest_name="Expiring Guest", duration_hours=-1.0)
    is_valid_exp, msg_exp, _ = verify_and_use_pin(db, expired_passcode.pin_code)
    assert is_valid_exp is False

def test_hardware_controller():
    res = hardware_system.unlock_door(duration_seconds=1)
    assert res["status"] == "UNLOCKED"
    assert hardware_system.get_status()["lock_status"] == "UNLOCKED"

def test_face_similarity():
    vec1 = [1.0] * 512
    vec2 = [1.0] * 512
    sim = face_engine.calculate_similarity(vec1, vec2)
    assert round(sim, 2) == 1.0
