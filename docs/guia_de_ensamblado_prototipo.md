# Guía de Ensamblado Físico: Prototipo de Fase 1 con tus Materiales Exactos
**Proyecto:** Sistema de Control de Acceso Mediante Reconocimiento Facial con Alimentación Solar  
**Fecha:** Julio 2026  

---

## 1. Materiales Utilizados en esta Fase

| Componente | Función en el Prototipo |
| :--- | :--- |
| **Arduino Uno / Nano** | Microcontrolador principal (recibe comandos USB de la laptop) |
| **Módulo Relé 5V (1 canal)** | Simula la apertura mecánica con un "clic" y luz indicadora de conmutación |
| **LED Tricolor / Bicolor de 2 Patas** | Indicador luminoso de estado (Rojo en espera / Verde en acceso concedido) |
| **Resistencia de $220\Omega$** | Protección para la pata de alimentación del LED |
| **Panel Solar Fotovoltaico 12V** | Captador de energía solar limpia |
| **Módulo Reductor LM2596S** | Paso de 12V a 5.0V estables |
| **Módulo Cargador TP4056 con protección** | Controlador de carga para batería Li-ion |
| **Batería Litio 18650 + Portabaterías** | Almacenamiento recargable de energía sustentable |
| **Módulo Cargador USB Dual con Display** | Eleva 3.7V de la batería a 5V regulados por USB |
| **Cámara Web de la Laptop** | Captura de video/rostro mediante la aplicación web |
| **Protoboard y Cables Jumper** | Conexiones de señal y alimentación |

---

## 2. Esquema Eléctrico y Diagrama de Conexión

```
                       [ PANEL SOLAR 12V ]
                                │
                                ▼ (12V DC)
                      [ Regulador LM2596S ]  ---> (Ajustar Tornillo a 5.0V Salida con Multímetro)
                                │
                                ▼ (5.0V DC)
                      [ Cargador TP4056 ] <───────> [ Batería Litio 18650 (3.7V) ]
                                │
                                ▼ (3.7V Salida BAT)
                      [ Módulo USB Dual Boost 5V ]
                                │
                                ├─────────────────────────────────────┐
                                ▼ (5V DC)                             ▼ (5V DC)
                     [ ARDUINO (USB / 5V) ]                 [ Módulo Relé 5V ]
                       │                                      │ VCC ──► 5V
                       ├ Pin 8  ──────────────────────────────┼ IN  ──► Señal
                       │                                      └ GND ──► GND
                       ├ Pin 11 ──► Resistencia 220Ω ──► LED 2 Patas (Pata 1 / Positiva)
                       └ Pin 10 ────────────────────────► LED 2 Patas (Pata 2 / Negativa)
```

---

## 3. Conexión del LED Tricolor / Bicolor de 2 Patas

Los LEDs de 2 patas bicolor/tricolor cambian de color invirtiendo la polaridad entre sus dos patitas:

```
        ┌────┐
        │    │
        └─┬──┘
    Pata 1 ───┤ │ ──► Resistencia 220Ω ──► Pin 11 de Arduino
    Pata 2 ───┤ │ ───────────────────────► Pin 10 de Arduino
```

* **Estado Reposo (Puerta Cerrada):** **Pin 11 HIGH** / **Pin 10 LOW** $\rightarrow$ El LED se enciende en **Color Rojo** (o estado standby).
* **Estado Acceso Concedido (UNLOCK):** **Pin 11 LOW** / **Pin 10 HIGH** $\rightarrow$ La polaridad se invierte y el LED cambia a **Color Verde** + El **Relé (Pin 8) conmuta con un "clic"** durante 5 segundos.
* **Estado Acceso Denegado (DENIED):** El LED parpadea en **Rojo** 3 veces rápidamente.

---

## 4. Pasos de Pasos de Ensamblado Paso a Paso

### Paso 1: Configurar la Alimentación Solar Regulada
1. Conecta la salida positiva (+) y negativa (-) del **Panel Solar 12V** a la entrada `IN+` y `IN-` del reductor **LM2596S**.
2. Pon las puntas de un multímetro en `OUT+` y `OUT-` del LM2596S y gira el pequeño tornillo dorado hacia la izquierda hasta que marque exactamente **5.0V**.
3. Conecta `OUT+` y `OUT-` del LM2596S a las entradas `IN+` y `IN-` del módulo **TP4056**.
4. Conecta la **Batería 18650** a los terminales `BAT+` y `BAT-` del TP4056.
5. Une las salidas del TP4056 a la entrada de batería del **Módulo Cargador USB Dual con Display**.
6. El puerto USB del módulo USB Dual alimentará con 5V regulados tu circuito de Arduino.

### Paso 2: Cableado del Módulo Relé de 5V
1. Conecta `VCC` del Relé al pin **5V** del Arduino (o línea positiva de la protoboard).
2. Conecta `GND` del Relé al **GND** del Arduino.
3. Conecta la pata `IN` (Señal de control) del Relé al **Pin Digital 8** del Arduino.

### Paso 3: Cableado del LED 2 Patas
1. Conecta la **Pata 1** del LED a una resistencia de **$220\Omega$** y luego al **Pin Digital 11** del Arduino.
2. Conecta la **Pata 2** del LED directamente al **Pin Digital 10** del Arduino.

---

## 5. Verificación de Funcionamiento

1. **Subir el código actualizado al Arduino:**
   * Abre Arduino IDE con el archivo:  
     `hardware/esp32_arduino_door/esp32_arduino_door.ino`
   * Súbelo a la placa.
2. **Prueba con la Web Web App:**
   * Entra en tu navegador a: [http://localhost:8000](http://localhost:8000)
   * Haz clic en **"Abrir Puerta Manualmente"**.
   * **Resultado:** El relé dará un "clic" audible encendiendo su LED integrado y el LED de 2 patas cambiará de Rojo a Verde durante 5 segundos antes de volver a su estado inicial.

---
*Guía adaptada específicamente para la lista exacta de materiales disponibles.*
