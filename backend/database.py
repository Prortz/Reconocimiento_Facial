from datetime import datetime, timedelta
import json
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text, Index, event
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from backend.config import DB_PATH, LOG_RETENTION_DAYS

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enables SQLite Write-Ahead Logging (WAL) mode for fast concurrent reads & writes."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    role = Column(String(50), default="Residente") # Residente, Admin, Familiar, etc.
    face_encoding = Column(Text, nullable=True)     # JSON array of floats for feature vector
    photo_path = Column(String(255), nullable=True)
    registered_at = Column(DateTime, default=datetime.utcnow)

    def set_encoding(self, encoding_vector: List[float]):
        self.face_encoding = json.dumps(encoding_vector)

    def get_encoding(self) -> Optional[List[float]]:
        if self.face_encoding:
            return json.loads(self.face_encoding)
        return None

class Passcode(Base):
    __tablename__ = "passcodes"

    id = Column(Integer, primary_key=True, index=True)
    guest_name = Column(String(100), nullable=False)
    pin_code = Column(String(10), nullable=False, index=True)
    valid_from = Column(DateTime, default=datetime.utcnow)
    valid_until = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True)
    usage_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class AccessLog(Base):
    __tablename__ = "access_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_name = Column(String(100), nullable=False)
    access_type = Column(String(20), nullable=False)  # "FACE", "PIN", "UNKNOWN"
    event_type = Column(String(20), nullable=False)   # "ENTRY", "EXIT", "DENIED"
    timestamp = Column(DateTime, default=datetime.utcnow)
    confidence = Column(Float, default=1.0)
    snapshot_path = Column(String(255), nullable=True)

class EventsLog(Base):
    """
    Optimized SQLite Access & Hardware Event Log schema with B-Tree indexes.
    """
    __tablename__ = "events_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    event_type = Column(String(50), nullable=False)   # e.g., 'DOOR_OPEN', 'SOLENOID_UNLOCK', 'SERVO_TRIGGER', 'UNKNOWN_ACCESS'
    actor_id = Column(String(100), nullable=False, default="SYSTEM_AUTO") # 'USER_ID', 'SYSTEM_AUTO', 'MANUAL'
    status = Column(String(20), nullable=False, default="SUCCESS")     # 'SUCCESS', 'FAILED', 'ERROR'
    snapshot_path = Column(String(255), nullable=True)
    details = Column(Text, nullable=True)                              # JSON payload for diagnostics

    __table_args__ = (
        Index("idx_events_log_timestamp", "timestamp"),
        Index("idx_events_log_type_status", "event_type", "status"),
    )

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# CRUD Functions for EventsLog

def log_event(
    db: Session,
    event_type: str,
    actor_id: str = "SYSTEM_AUTO",
    status: str = "SUCCESS",
    snapshot_path: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None
) -> EventsLog:
    """Inserts a structured diagnostic/access event log into SQLite events_log table."""
    details_str = json.dumps(details) if details is not None else None
    event_entry = EventsLog(
        event_type=event_type,
        actor_id=actor_id,
        status=status,
        snapshot_path=snapshot_path,
        details=details_str
    )
    db.add(event_entry)
    db.commit()
    db.refresh(event_entry)
    return event_entry

def query_events(
    db: Session,
    limit: int = 100,
    event_type: Optional[str] = None,
    status: Optional[str] = None,
    actor_id: Optional[str] = None,
    search: Optional[str] = None
) -> List[EventsLog]:
    """Queries events_log using B-Tree indexes on timestamp and (event_type, status)."""
    query = db.query(EventsLog)
    if event_type and event_type != "ALL":
        query = query.filter(EventsLog.event_type == event_type)
    if status and status != "ALL":
        query = query.filter(EventsLog.status == status)
    if actor_id:
        query = query.filter(EventsLog.actor_id == actor_id)
    if search:
        query = query.filter(
            (EventsLog.actor_id.ilike(f"%{search}%")) |
            (EventsLog.event_type.ilike(f"%{search}%")) |
            (EventsLog.details.ilike(f"%{search}%"))
        )

    return query.order_by(EventsLog.timestamp.desc()).limit(limit).all()

def cleanup_old_events(db: Session, days: int = LOG_RETENTION_DAYS) -> int:
    """Deletes events older than retention period."""
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    deleted_count = db.query(EventsLog).filter(EventsLog.timestamp < cutoff_date).delete()
    db.commit()
    return deleted_count

