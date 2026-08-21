import pytest
import sqlite3
import json
from datetime import datetime, timedelta
from sqlalchemy import create_engine, inspect, event
from sqlalchemy.orm import sessionmaker

from backend.database import Base, EventsLog, log_event, query_events, cleanup_old_events
from backend.camera import camera_system, CameraManager
from backend.main import execute_access_control_flow


def setup_test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return engine, Session()


def test_events_log_indexes_and_schema():
    engine, db = setup_test_db()
    inspector = inspect(engine)

    # Check table existence
    tables = inspector.get_table_names()
    assert "events_log" in tables

    # Check explicit B-Tree indexes
    indexes = inspector.get_indexes("events_log")
    index_names = [idx["name"] for idx in indexes]
    assert "idx_events_log_timestamp" in index_names
    assert "idx_events_log_type_status" in index_names

def test_log_event_and_query_events():
    engine, db = setup_test_db()

    # Insert test events
    e1 = log_event(db, event_type="DOOR_OPEN", actor_id="USER_001", status="SUCCESS", details={"method": "FACE"})
    e2 = log_event(db, event_type="SOLENOID_UNLOCK", actor_id="SYSTEM_AUTO", status="SUCCESS")
    e3 = log_event(db, event_type="UNKNOWN_ACCESS", actor_id="GUEST_BAD_PIN", status="FAILED", details={"reason": "Invalid PIN"})

    assert e1.id is not None
    assert e2.id is not None
    assert e3.id is not None

    # Query filtered by event_type
    door_events = query_events(db, event_type="DOOR_OPEN")
    assert len(door_events) == 1
    assert door_events[0].actor_id == "USER_001"

    # Query filtered by status
    failed_events = query_events(db, status="FAILED")
    assert len(failed_events) == 1
    assert failed_events[0].actor_id == "GUEST_BAD_PIN"

    # Query filtered by search string
    search_events = query_events(db, search="Invalid PIN")
    assert len(search_events) == 1
    assert search_events[0].event_type == "UNKNOWN_ACCESS"

def test_cleanup_old_events():
    engine, db = setup_test_db()

    now = datetime.utcnow()
    old_time = now - timedelta(days=45)

    e_recent = EventsLog(event_type="DOOR_OPEN", actor_id="U1", timestamp=now, status="SUCCESS")
    e_old = EventsLog(event_type="DOOR_OPEN", actor_id="U2", timestamp=old_time, status="SUCCESS")

    db.add_all([e_recent, e_old])
    db.commit()

    deleted = cleanup_old_events(db, days=30)
    assert deleted == 1

    remaining = db.query(EventsLog).all()
    assert len(remaining) == 1
    assert remaining[0].actor_id == "U1"

def test_camera_fallback_and_capture_resilience():
    cm = CameraManager()
    # Execute capture (if EZVIZ IP cam is offline, it automatically falls back or returns safely without throwing unhandled exceptions)
    success, snapshot_path, source_used, error_msg = cm.capture_snapshot(timeout_seconds=0.5)

    # Must return a tuple of 4 elements without raising exceptions
    assert isinstance(success, bool)
    assert source_used in ["EZVIZ_RTSP", "LOCAL_WEBCAM", "NONE"]
    if not success:
        assert isinstance(error_msg, str)
        assert len(error_msg) > 0

def test_execute_access_control_flow():
    res = execute_access_control_flow(
        event_type="SERVO_TRIGGER",
        actor_id="TEST_ACTOR",
        duration_seconds=1,
        details={"test_key": "test_val"}
    )

    assert "event_id" in res
    assert res["event_type"] == "SERVO_TRIGGER"
    assert res["actor_id"] == "TEST_ACTOR"
    assert res["status"] in ["SUCCESS", "ERROR"]
