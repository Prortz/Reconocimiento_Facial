import os
import json
import logging
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from backend.database import AccessLog, User, Passcode, EventsLog, query_events
from backend.passcode_engine import create_guest_passcode
from backend.hardware_controller import hardware_system
from backend.main import execute_access_control_flow
from backend.config import GEMINI_API_KEY

logger = logging.getLogger("AIAssistant")

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

class SmartAccessAssistant:
    def __init__(self):
        self.client = None
        self._init_client()

    def _get_api_key(self) -> str:
        return GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")

    def _init_client(self):
        api_key = self._get_api_key()
        if genai and api_key and not self.client:
            try:
                self.client = genai.Client(api_key=api_key)
                logger.info("Cliente Gemini AI inicializado exitosamente.")
            except Exception as e:
                logger.warning(f"No se pudo inicializar el Cliente Gemini AI: {e}")

    def query_access_history(self, db: Session, limit: int = 15) -> str:
        """Queries access & hardware history from indexed events_log table with fallback to access_logs."""
        events = query_events(db, limit=limit)
        if events:
            lines = []
            for e in events:
                dt_str = e.timestamp.strftime("%d/%m/%Y %H:%M:%S")
                status_str = f"[{e.status}]" if e.status else ""
                lines.append(f"• [{dt_str}] Actor/Usuario: {e.actor_id} | Evento: {e.event_type} {status_str}")
            return "\n".join(lines)

        # Fallback to legacy AccessLog if events_log is empty
        logs = db.query(AccessLog).order_by(AccessLog.timestamp.desc()).limit(limit).all()
        if not logs:
            return "No hay registros de acceso grabados aún en el sistema."
        
        lines = []
        for l in logs:
            dt_str = l.timestamp.strftime("%d/%m/%Y %H:%M:%S")
            lines.append(f"• [{dt_str}] Usuario: {l.user_name} | Método: {l.access_type} | Evento: {l.event_type}")
        return "\n".join(lines)

    def process_message(self, user_prompt: str, db: Session) -> str:
        """Processes user prompt via AI rules or Gemini LLM model."""
        prompt_lower = user_prompt.lower()
        self._init_client()

        # 1. Action: Unlock door via AI chat
        if any(w in prompt_lower for w in ["abre la puerta", "abrir puerta", "unlock door", "dar acceso", "desbloquear", "abrir"]):
            res = execute_access_control_flow(
                event_type="SOLENOID_UNLOCK",
                actor_id="ASISTENTE_IA",
                duration_seconds=5,
                details={"command_prompt": user_prompt}
            )
            return "✨ 🚪 **¡Mecanismo de Puerta Activado!** ✨\n\n🟢 Se envió la señal de apertura por 5 segundos. ¡Puerta desbloqueada y fotograma capturado!"

        # 2. Action: Create Visitor PIN via AI chat
        if any(w in prompt_lower for w in ["genera una clave", "crear clave", "crear pin", "código para", "clave para", "generar pin", "generar clave"]):
            words = user_prompt.split()
            guest_name = "Visita Especial"
            if "para" in words:
                idx = words.index("para")
                if idx + 1 < len(words):
                    guest_name = words[idx + 1].capitalize()
            
            passcode = create_guest_passcode(db, guest_name=guest_name, duration_hours=4.0)
            return (f"🎟️ **¡Clave Temporal de Acceso Lista!** 🔑\n\n"
                    f"👤 **Invitado/a**: `{passcode.guest_name}`\n"
                    f"🔢 **Código PIN**: `{passcode.pin_code}`\n"
                    f"⏳ **Validez**: 4 Horas (Vence a las {passcode.valid_until.strftime('%H:%M:%S')})\n\n"
                    f"💡 *Tu visitante ya puede ingresar este código en el teclado táctil.*")

        # 3. Action: Query Users / Residents
        if any(w in prompt_lower for w in ["residentes", "usuarios", "quienes estan registrados", "quiénes están registrados", "quien vive"]):
            users = db.query(User).all()
            if not users:
                return "👥 **Residentes Registrados**: Aún no hay personas registradas en el sistema. ¡Usa el botón **Registrar Nuevo Residente** para agregar el primero!"
            user_list = "\n".join([f"• 👤 **{u.name}** ({u.role})" for u in users])
            return f"🏡 **Residentes Registrados en Casa ({len(users)})**:\n\n{user_list}"

        # 4. If Gemini Client is available, use LLM with full context
        if self.client:
            try:
                logs_context = self.query_access_history(db, limit=20)
                passcodes = db.query(Passcode).filter(Passcode.is_active == True).all()
                active_pins = ", ".join([f"{p.guest_name} ({p.pin_code})" for p in passcodes]) or "Ninguna"

                system_instruction = (
                    "Eres el Asistente Virtual Inteligente y amigable de Smart Access Home. "
                    "Responde con entusiasmo, claridad y utilizando emojis divertidos y profesionales en español. "
                    "Tienes acceso en tiempo real a los siguientes datos del hogar:\n\n"
                    f"HISTORIAL RECIENTE DE EVENTOS Y ACCESOS:\n{logs_context}\n\n"
                    f"CLAVES TEMPORALES ACTIVAS:\n{active_pins}\n\n"
                    "Responde a la consulta del usuario de forma precisa basándote en estos datos."
                )

                # Try SOTA Gemini models sequentially
                for model_name in ["gemini-2.0-flash", "gemini-1.5-flash"]:
                    try:
                        response = self.client.models.generate_content(
                            model=model_name,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                temperature=0.3
                            )
                        )
                        if response and response.text:
                            return response.text
                    except Exception as model_err:
                        logger.warning(f"Error intentando modelo {model_name}: {model_err}")

            except Exception as e:
                logger.error(f"Error en consulta Gemini API: {e}")

        # 5. Robust Fallback Rule Engine for local queries (without API Key or if LLM fails)
        if any(w in prompt_lower for w in ["quien", "quién", "entró", "entro", "registros", "llegó", "llego", "historial", "ultimos", "últimos", "desbloqueo", "desbloqueó", "abrió", "abrio"]):
            logs_summary = self.query_access_history(db, limit=10)
            return f"📜 **Últimos Eventos y Accesos Registrados** 📊:\n\n{logs_summary}"

        if any(w in prompt_lower for w in ["hola", "buenos dias", "buenas tardes", "buenas noches", "hey"]):
            return "👋 ¡Hola! Soy tu **Asistente Virtual Smart Access** 🤖. Puedo informarte de quién ha entrado o desbloqueado la puerta, generar claves para tus visitas o abrir la puerta. ¿En qué te ayudo hoy?"

        return ("🤖 **¿En qué puedo ayudarte?** 👇\n\n"
                "• 🚪 *'Abre la puerta'*\n"
                "• 🔑 *'Genera una clave para Carlos'*\n"
                "• 📜 *'¿Quién desbloqueó la puerta?'*\n"
                "• 👤 *'¿Quiénes son los residentes?'*")

assistant_service = SmartAccessAssistant()

