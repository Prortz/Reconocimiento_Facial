import random
import string
from datetime import datetime, timedelta
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from backend.database import Passcode, AccessLog
from backend.hardware_controller import hardware_system

def generate_random_pin(length: int = 6) -> str:
    """Generates a random numerical 6-digit PIN code."""
    return ''.join(random.choices(string.digits, k=length))

def create_guest_passcode(
    db: Session,
    guest_name: str,
    duration_hours: float = 4.0,
    custom_pin: Optional[str] = None
) -> Passcode:
    """
    Creates a new temporary PIN for a guest valid for `duration_hours`.
    """
    pin = custom_pin if custom_pin else generate_random_pin(6)
    valid_from = datetime.utcnow()
    valid_until = valid_from + timedelta(hours=duration_hours)

    passcode = Passcode(
        guest_name=guest_name,
        pin_code=pin,
        valid_from=valid_from,
        valid_until=valid_until,
        is_active=True,
        usage_count=0
    )
    db.add(passcode)
    db.commit()
    db.refresh(passcode)
    return passcode

def verify_and_use_pin(db: Session, pin_code: str) -> Tuple[bool, str, str]:
    """
    Validates entered PIN against database.
    Returns: (is_valid, message, guest_name)
    """
    now = datetime.utcnow()
    passcode = db.query(Passcode).filter(
        Passcode.pin_code == pin_code,
        Passcode.is_active == True
    ).first()

    if not passcode:
        # Log failed attempt
        log = AccessLog(
            user_name="DESCONOCIDO (PIN)",
            access_type="PIN",
            event_type="DENIED",
            confidence=0.0
        )
        db.add(log)
        db.commit()
        return False, "Código PIN incorrecto o no existente.", ""

    if passcode.valid_until < now:
        passcode.is_active = False
        db.commit()
        
        log = AccessLog(
            user_name=f"VISITA EXPARADA ({passcode.guest_name})",
            access_type="PIN",
            event_type="DENIED",
            confidence=0.0
        )
        db.add(log)
        db.commit()
        return False, f"El código PIN para {passcode.guest_name} ha expirado.", passcode.guest_name

    # PIN is Valid! Unlock Door!
    passcode.usage_count += 1
    
    # Log Entry Event
    log = AccessLog(
        user_name=f"VISITA: {passcode.guest_name}",
        access_type="PIN",
        event_type="ENTRY",
        confidence=1.0
    )
    db.add(log)
    db.commit()

    # Trigger Mechanical Door Unlock
    hardware_system.unlock_door(duration_seconds=5)

    return True, f"Bienvenido/a {passcode.guest_name}. Acceso permitido.", passcode.guest_name
