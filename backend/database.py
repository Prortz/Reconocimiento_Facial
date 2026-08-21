from datetime import datetime
import json
from typing import Optional, List
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import DB_PATH

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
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

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
