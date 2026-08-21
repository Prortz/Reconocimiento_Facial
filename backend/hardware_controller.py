import time
import threading
import logging
import httpx
import backend.config as config

try:
    import serial
except ImportError:
    serial = None

logger = logging.getLogger("HardwareController")

class HardwareController:
    def __init__(self):
        self.lock_status = "LOCKED"  # "LOCKED" or "UNLOCKED"
        self.last_unlocked_at = 0
        self.serial_conn = None
        self.last_error = ""
        self._lock = threading.Lock()

    @property
    def mode(self) -> str:
        return config.HARDWARE_MODE.upper()

    @property
    def port(self) -> str:
        return config.SERIAL_PORT

    @property
    def baudrate(self) -> int:
        return config.SERIAL_BAUDRATE

    def _ensure_serial_connected(self) -> bool:
        if not serial:
            self.last_error = "Librería pyserial no instalada"
            return False

        if self.serial_conn and self.serial_conn.is_open:
            return True

        try:
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(1.5)  # Espera reinicio de Arduino tras conexión DTR
            self.last_error = ""
            logger.info(f"Conectado exitosamente al Arduino en puerto {self.port}")
            return True
        except serial.SerialException as e:
            err_str = str(e)
            if "Acceso denegado" in err_str or "PermissionError" in err_str or "13" in err_str:
                self.last_error = f"El puerto {self.port} está Ocupado. ¡Por favor CIERRA el Monitor Serie en Arduino IDE!"
            else:
                self.last_error = f"No se pudo conectar al puerto {self.port}: {e}"
            logger.warning(self.last_error)
            self.serial_conn = None
            return False

    def unlock_door(self, duration_seconds: int = 5) -> dict:
        """
        Triggers door unlock signal to mechanical lock hardware (or simulation).
        Auto-relocks after `duration_seconds`.
        """
        with self._lock:
            self.lock_status = "UNLOCKED"
            self.last_unlocked_at = time.time()
            current_mode = self.mode

            if current_mode == "SERIAL":
                if self._ensure_serial_connected():
                    try:
                        self.serial_conn.write(b"UNLOCK\n")
                        self.serial_conn.flush()
                        logger.info("Enviado comando UNLOCK por Serial a Arduino.")
                    except Exception as e:
                        logger.error(f"Error escribiendo en serial: {e}")
                        self.last_error = f"Error enviando comando a Arduino: {e}"
                        self.serial_conn = None
                else:
                    logger.warning(f"No se pudo enviar UNLOCK. Motivo: {self.last_error}")

            elif current_mode == "WEBHOOK":
                try:
                    threading.Thread(target=self._call_webhook, daemon=True).start()
                except Exception as e:
                    logger.error(f"Error llamando webhook: {e}")
            else:
                logger.info(f"[SIMULACIÓN] Puerta Desbloqueada por {duration_seconds}s.")

            # Programar reloqueo automático
            threading.Thread(target=self._auto_relock, args=(duration_seconds,), daemon=True).start()

            return {
                "status": "UNLOCKED",
                "message": f"Puerta desbloqueada por {duration_seconds} segundos",
                "mode": current_mode,
                "port": self.port if current_mode == "SERIAL" else None,
                "error": self.last_error if current_mode == "SERIAL" and self.last_error else None
            }

    def _call_webhook(self):
        try:
            with httpx.Client(timeout=3.0) as client:
                client.post(config.ESP32_WEBHOOK_URL, json={"action": "UNLOCK", "duration": 5})
        except Exception as e:
            logger.error(f"Webhook request failed: {e}")

    def _auto_relock(self, delay: int):
        time.sleep(delay)
        with self._lock:
            self.lock_status = "LOCKED"
            if self.mode == "SERIAL" and self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.write(b"LOCK\n")
                    self.serial_conn.flush()
                except Exception as e:
                    pass
            logger.info("[HARDWARE] Cerrojo Bloqueado (LOCKED).")

    def get_status(self) -> dict:
        connected = False
        if self.mode == "SERIAL":
            connected = self._ensure_serial_connected()
        return {
            "lock_status": self.lock_status,
            "hardware_mode": self.mode,
            "serial_port": self.port,
            "serial_connected": connected,
            "error_message": self.last_error if self.mode == "SERIAL" else None,
            "last_unlocked_at": self.last_unlocked_at
        }

hardware_system = HardwareController()

