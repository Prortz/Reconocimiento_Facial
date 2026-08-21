# 📋 Guía Completa de Requerimientos, Instalación y Publicación en GitHub

Este documento contiene la lista detallada de **todos los requisitos previos**, la **guía paso a paso con comandos** para instalar y ejecutar el sistema en cualquier computadora (Windows, Linux, macOS) y la **guía para subir el proyecto a GitHub**.

---

## 🛠️ 1. Requisitos Previos del Sistema

### 💻 Requisitos de Software
1. **Python 3.10, 3.11 o 3.12**:
   - Descarga desde: [python.org](https://www.python.org/downloads/)
   - *Nota Importante en Windows*: Al instalar, marca la casilla **"Add Python to PATH"**.
2. **Git** (Para clonar y subir a GitHub):
   - Descarga desde: [git-scm.com](https://git-scm.com/downloads)
   - O instala en Windows vía PowerShell con: `winget install --id Git.Git -e --source winget`

### 📷 Requisitos de Hardware
- **Cámara Web**: Cámara USB o integrada en laptop.
- **Hardware de Puerta (Opcional para modo real)**:
  - Arduino Uno / Nano o ESP32.
  - Servo Motor SG90 o Módulo Relé de 5V.
  - LED Verde y zumbador/buzzer (opcional).

---

## 📦 2. Requerimientos de Librerías (Python Packages)

El proyecto utiliza las siguientes dependencias de Python especificadas en `requirements.txt`:

| Librería | Versión Mínima | Propósito |
| :--- | :--- | :--- |
| **fastapi** | `>=0.110.0` | Framework web rápido para la API Backend |
| **uvicorn[standard]** | `>=0.28.0` | Servidor ASGI para ejecutar FastAPI |
| **opencv-python** | `>=4.9.0.80` | Procesamiento de video de cámara y operaciones de imagen |
| **mediapipe** | `>=0.10.11` | Detección facial y extracción de landmarks |
| **numpy** | `>=1.26.4` | Cálculos matemáticos y comparación de vectores faciales |
| **sqlalchemy** | `>=2.0.28` | ORM para gestión de base de datos SQLite |
| **pydantic** | `>=2.6.4` | Validación de datos y modelos API |
| **pillow** | `>=10.2.0` | Manipulación e inspección de imágenes |
| **pyserial** | `>=3.5` | Comunicación serie USB con Arduino/ESP32 |
| **httpx** | `>=0.27.0` | Cliente HTTP para llamadas a webhooks y APIs externas |
| **google-genai** | `>=0.1.1` | Integración con Asistente de IA (Gemini) |
| **python-multipart** | `>=0.0.9` | Carga de archivos y formulario multipart en FastAPI |

---

## 🚀 3. Guía de Instalación y Ejecución Paso a Paso

### 🪟 En Windows (PowerShell / Terminal)

#### Paso 1: Clonar o Descargar el Proyecto
```powershell
git clone https://github.com/TU_USUARIO/Reconocimiento_Facial.git
cd Reconocimiento_Facial
```

#### Paso 2: Crear el Entorno Virtual
```powershell
python -m venv .venv
```

#### Paso 3: Activar el Entorno Virtual
```powershell
# En PowerShell:
.\.venv\Scripts\Activate.ps1

# O en Command Prompt (CMD):
.venv\Scripts\activate.bat
```

#### Paso 4: Instalar las Dependencias
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

#### Paso 5: Configurar Archivo de Entorno (Opcional)
Copia el archivo `.env.example` como `.env`:
```powershell
Copy-Item .env.example .env
```
*Si deseas usar el Asistente por Inteligencia Artificial, abre `.env` y coloca tu `GEMINI_API_KEY`.*

#### Paso 6: Iniciar el Servidor
```powershell
python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

---

### 🐧 En Linux (Ubuntu / Debian / Raspberry Pi OS)

#### Paso 1: Instalar dependencias del sistema operativo
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git libgl1-mesa-glx libglib2.0-0
```

#### Paso 2: Clonar el Repositorio
```bash
git clone https://github.com/TU_USUARIO/Reconocimiento_Facial.git
cd Reconocimiento_Facial
```

#### Paso 3: Crear y Activar Entorno Virtual
```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Paso 4: Instalar Librerías
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

#### Paso 5: Iniciar el Servidor
```bash
python3 -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

---

## 🌐 4. Acceso a la Aplicación Web

Una vez iniciado Uvicorn:
- **Desde la misma PC**: Abre `http://localhost:8000` en tu navegador.
- **Desde Celulares o Celulares/Tablets en la misma red Wi-Fi**:
  1. Averigua tu IP local (en Windows ejecuta `ipconfig`, en Linux `hostname -I`).
  2. Abre en el celular el navegador con la dirección: `http://TU_IP_LOCAL:8000` (ejemplo: `http://192.168.1.15:8000`).

---

## 🐙 5. Guía para Subir el Proyecto a GitHub

Si deseas subir tu código a GitHub para descargarlo y usarlo en cualquier lugar, sigue estos pasos:

### Paso 1: Verificar el archivo `.gitignore`
Asegúrate de que exista el archivo `.gitignore` en la raíz (ya creado) para evitar subir carpetas pesadas (`.venv`, `__pycache__`) o datos privados (`.env`, fotos guardadas, base de datos).

### Paso 2: Inicializar el Repositorio Git Local
Abre tu terminal en la carpeta del proyecto (`Reconocimiento_Facial`):

```powershell
# 1. Inicializar git
git init

# 2. Configurar tu nombre y correo en Git (si no lo has hecho antes)
git config --global user.name "Tu Nombre"
git config --global user.email "tu_email@ejemplo.com"

# 3. Agregar los archivos al área de preparación
git add .

# 4. Crear el primer commit
git commit -m "Initial commit: Sistema de Reconocimiento Facial y Control de Acceso"
```

### Paso 3: Crear el Repositorio en GitHub
1. Entra a [GitHub.com](https://github.com/) e inicia sesión.
2. Haz clic en el botón **"+"** (arriba a la derecha) -> **New repository**.
3. Ponle nombre al repositorio: `Reconocimiento_Facial`.
4. Elige si será **Público** o **Privado**.
5. **IMPORTANTE**: No marques las casillas de *"Add a README file"*, *"Add .gitignore"* ni *"Choose a license"* (ya los tenemos localmente).
6. Haz clic en **Create repository**.

### Paso 4: Vincular y Subir (Push) a GitHub
Copia la URL de tu nuevo repositorio que te muestra GitHub y ejecuta:

```powershell
# Cambiar el nombre de la rama principal a main
git branch -M main

# Enlazar tu carpeta local con GitHub (reemplaza con tu URL)
git remote add origin https://github.com/TU_USUARIO/Reconocimiento_Facial.git

# Subir los archivos
git push -u origin main
```

¡Listo! Tu proyecto ya estará seguro y disponible en GitHub para clonarlo desde cualquier lugar.
