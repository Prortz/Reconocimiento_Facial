# 🛡️ Smart Access Home - Reconocimiento Facial, Claves Temporales y Asistente IA

Sistema inteligente portable de control de acceso a vivienda con reconocimiento facial en tiempo real, claves temporales para visitas, activación de cerradura mecánica / relé de luz verde y asistente virtual por IA.

---

## 🌟 Características Principales

1. **Reconocimiento Facial en Tiempo Real**:
   - Detección visual con recuadros interactivos y cálculo de confianza.
   - Activación inmediata de **Luz Verde + Sonido de Acceso Concedido**.
   - Registro automático de **ENTRADAS** y **SALIDAS** según cooldown.
   - Registro de visitantes desconocidos con fotografía de captura (snapshot).

2. **Acceso por Claves Temporales para Visitas**:
   - Generación de códigos PIN numéricos con tiempo de validez (ej. 4 horas).
   - Teclado digital numérico en la pantalla táctil para que las visitas ingresen su clave.

3. **Control de Cerradura Mecánica y Circuito Hardware**:
   - Módulo integrado para enviar señal de apertura a **Arduino (vía USB Serial)** o **ESP32 (vía Webhook HTTP)** para mover un servo motor o relé de puerta.
   - Modo **Simulación** automático cuando no hay tarjeta física conectada.

4. **Asistente Virtual por IA Integrado**:
   - Responde en lenguaje natural preguntas sobre el historial de ingresos (*"¿A qué hora llegó Juan hoy?"*).
   - Ejecuta comandos por chat (*"Genera una clave para Maria"*, *"Abre la puerta"*).

5. **Multiplataforma y Móvil (PWA)**:
   - Funciona desde cualquier laptop, PC, tablet o smartphone en la red Wi-Fi local.

---

## 📋 Requerimientos e Instalación Completa

Consulta la guía detallada de instalación, requisitos del sistema y publicación en GitHub en:
👉 [**REQUERIMIENTOS_E_INSTALACION.md**](REQUERIMIENTOS_E_INSTALACION.md)

---

## 🚀 Guía de Inicio Rápido

### 1. Instalar Requisitos
```powershell
pip install -r requirements.txt
```

### 2. Iniciar el Servidor Backend

Abre una terminal PowerShell en este directorio y ejecuta:

```powershell
# Inicia el servidor uvicorn
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Abrir la Aplicación

- **En esta PC**: Abre tu navegador en `http://localhost:8000`
- **Desde tu Celular o Móvil**: Conecta el celular a la misma red Wi-Fi de la laptop y abre en el navegador la IP local de tu laptop (ejemplo: `http://192.168.1.15:8000`).

---

## 🔌 Conexión del Circuito y Mecanismo de Puerta (Hardware)

El código fuente para Arduino o ESP32 se encuentra en `hardware/esp32_arduino_door.ino`.

1. Conecta un Servo Motor al Pin 9 o un Relé al Pin 8.
2. Conecta un LED Verde al Pin 12.
3. Carga el programa a tu placa.
4. En el archivo `.env` o variables de entorno define `HARDWARE_MODE=SERIAL` y `SERIAL_PORT=COM3`.

---

## 📁 Estructura del Proyecto

- `backend/app.py`: Servidor API FastAPI.
- `backend/face_engine.py`: Motor de detección y emparejamiento de rostros.
- `backend/passcode_engine.py`: Gestor de PINs temporales de visitas.
- `backend/hardware_controller.py`: Interfaz con Arduino/ESP32.
- `backend/assistant.py`: Servidor del Asistente Virtual IA.
- `frontend/`: Interfaz web responsiva estilo PWA con teclado táctil y visor de cámara.
- `hardware/`: Código C++ / Arduino para circuito mecánico de puerta.
- `data/`: Base de datos SQLite y fotografías guardadas.
