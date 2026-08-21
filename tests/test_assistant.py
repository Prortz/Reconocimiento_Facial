import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database import Base, User, EventsLog, log_event
from backend.assistant import assistant_service

def setup_test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()

def test_assistant_query_events_history():
    db = setup_test_db()
    
    # Add dummy events
    log_event(db, event_type="DOOR_OPEN", actor_id="Juan Perez", status="SUCCESS")
    log_event(db, event_type="SOLENOID_UNLOCK", actor_id="MANUAL_UI", status="SUCCESS")

    res = assistant_service.process_message("¿Quién desbloqueó la puerta?", db)
    assert "Juan Perez" in res or "MANUAL_UI" in res
    assert "Últimos Eventos" in res or "Actor/Usuario" in res

def test_assistant_unlock_command():
    db = setup_test_db()
    res = assistant_service.process_message("Abre la puerta por favor", db)
    assert "¡Mecanismo de Puerta Activado!" in res or "desbloqueada" in res

def test_assistant_create_pin():
    db = setup_test_db()
    res = assistant_service.process_message("Genera una clave para Maria", db)
    assert "Maria" in res
    assert "Código PIN" in res

def test_assistant_list_residents():
    db = setup_test_db()
    db.add(User(name="Ana Gomez", role="Admin"))
    db.commit()

    res = assistant_service.process_message("¿Quiénes son los residentes?", db)
    assert "Ana Gomez" in res
    assert "Residentes Registrados" in res
