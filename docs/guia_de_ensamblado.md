# Guía de Ensamblado Físico: Maqueta de Puerta Inteligente Ecológica
**Proyecto:** Sistema de Control de Acceso Mediante Reconocimiento Facial con Alimentación Solar  
**Versión:** 1.0 (Maqueta Completa) / **Fase 1 (Prototipo Inicial LED RGB + Relé sin Cerrojo Solenoide disponible en [guia_de_ensamblado_prototipo.md](guia_de_ensamblado_prototipo.md))**  
**Fecha:** Julio 2026  


---

## 1. Introducción y Objetivo

Esta guía describe paso a paso la construcción física y el cableado eléctrico de la maqueta a escala del proyecto. El sistema integra un cerrojo electromecánico (solenoide de 5V) activado mediante **Arduino** tras recibir la confirmación de reconocimiento facial desde un algoritmo en Python (con cámara Nexxt). El sistema de energía es **autosostenible y ecológico**, alimentado por una batería de litio 18650 recargada mediante un **panel solar de 12V**.

---

## 2. Lista de Materiales y Herramientas

### A. Componentes Electrónicos y de Energía
| Cantidad | Componente | Función |
| :--- | :--- | :--- |
| 1 | Placa Arduino Uno / Nano / ESP32 | Microcontrolador de la puerta |
| 1 | Cerrojo Solenoide de 5V | Actuador mecánico para traba/apertura |
| 1 | Módulo Relé de 5V (1 canal) | Conmutador de potencia para el cerrojo |
| 1 | Diodo 1N4007 | Diodo de protección anti-retorno (flyback) |
| 1 | Panel Solar de 12V (aprox. 3W - 5W) | Captador de energía renovable |
| 1 | Módulo Reductor LM2596S (Step-down) | Convierte los 12V del panel a 5V regulados |
| 1 | Módulo Cargador TP4056 (con protección 1S) | Carga segura de la pila de litio |
| 1 | Pila Recargable Li-ion 18650 (3.7V) | Almacenamiento de energía |
| 1 | Portabaterías para 18650 | Soporte para las pilas |
| 1 | Módulo Cargador USB Dual con Display | Elevador (Boost) a 5V y monitor de carga |
| 1 | Cámara Nexxt (USB / IP) | Captura de video/rostro |
| 1 | Protoboard (Breadboard) estándar | Base para circuitos de prueba |
| 2 | LEDs (1 Verde, 1 Rojo) + 2 Resistencias de 220Ω | Indicación de estado visual |
| Varios | Cables Jumper (Macho-Macho, Macho-Hembra) | Conexión de señales y alimentación |

### B. Materiales Estructurales
* 1 Base de madera MDF o Trupán (aprox. $30 \text{ cm} \times 40 \text{ cm}$).
* Planchas de MDF o madera balsa ($3 \text{ mm}$) para el marco y la hoja de la puerta.
* 2 Bisagras pequeñas de maqueta ($1.5 \text{ cm}$).
* Pegamento blanco para madera / Silicona caliente.
* Cúter, regla y destornilladores pequeños.

---

## 3. Esquema Eléctrico y Flujo de Alimentación

```
[ Panel Solar 12V ]
       │
       ▼ (12V DC)
[ Regulador LM2596S ]  --->  (Ajustar potenciómetro a 5.0V Salida)
       │
       ▼ (5.0V DC)
[ Cargador TP4056 ] <───────> [ Batería 18650 (3.7V) ]
       │
       ▼ (3.7V DC Salida Bat)
[ Módulo USB Dual Boost 5V ]
       │
       ├───────────────────────────────────────┐
       ▼ (5V DC)                               ▼ (5V DC)
[ Arduino (VCC / USB) ]                [ Módulo Relé (VCC) ]
  │ Pin 8 (Relay)                         │ NO (Normalmente Abierto)
  ├ Pin 12 (LED Verde)                    └──────► [ Solenoide 5V ] ──► GND
  └ Pin 11 (LED Rojo)                              (Diodo 1N4007 antiparalelo)
```

---

## 4. Pasos de Construcción y Ensamblado

### Paso 1: Armado de la Estructura de la Maqueta
1. **Corte del Marco y Puerta:** Corta un marco rectangular de madera ($20 \text{ cm} \times 30 \text{ cm}$) y una puerta ($14.5 \text{ cm} \times 24.5 \text{ cm}$) asegurando que gire libremente.
2. **Instalación de Bisagras:** Une la hoja de la puerta al marco mediante las dos bisagras pequeñas.
3. **Fijación en la Base:** Pega el marco de la puerta de forma vertical sobre la base de MDF.
4. **Montaje del Cerrojo:** Instala el cerrojo solenoide de 5V en el marco lateral de la puerta. Alinea el vástago del solenoide con la perforación o traba en la hoja de la puerta.
5. **Montaje de la Cámara:** Coloca la cámara Nexxt en la parte superior central del marco apuntando hacia el área de lectura del rostro.
6. **Soporte Solar:** Construye una pequeña pestaña inclinada a $30^\circ$ en la parte superior trasera para fijar el panel solar.

---

### Paso 2: Configuración del Sistema de Energía Solar
1. **Regulación Inicial del LM2596S (¡IMPORTANTE!):**
   * Conecta las entradas `IN+` y `IN-` del LM2596S a los cables del panel solar (o a una fuente de 12V).
   * Coloca las puntas de un multímetro en `OUT+` y `OUT-`.
   * Gira el potenciómetro de precisión (pequeño tornillo dorado) a la izquierda hasta que la lectura del multímetro marque exactamente **5.0V**.
2. **Conexión al Cargador TP4056:**
   * Une `OUT+` del LM2596S a la entrada `IN+` del TP4056.
   * Une `OUT-` del LM2596S a la entrada `IN-` del TP4056.
3. **Conexión de la Batería 18650:**
   * Solda o conecta el positivo del portabaterías 18650 al pin `BAT+` del TP4056.
   * Conecta el negativo del portabaterías al pin `BAT-` del TP4056.
4. **Conexión al Módulo USB Dual Boost:**
   * Conecta las salidas del TP4056 (`OUT+` y `OUT-`) a los terminales de entrada de batería del Módulo Cargador USB Dual (`B+` y `B-`).
   * El puerto de salida USB del módulo dual proporcionará $5\text{V}$ estables regulados para la electrónica.

---

### Paso 3: Cableado del Circuito de Control y Actuador

1. **Alimentación del Arduino y Protoboard:**
   * Conecta un cable USB del módulo cargador dual al puerto USB del Arduino (o bien del pin 5V USB a la línea positiva de la protoboard y GND al GND común).
2. **Conexión del Módulo Relé de 5V:**
   * `VCC` del Relé $\rightarrow$ Línea de 5V de la protoboard.
   * `GND` del Relé $\rightarrow$ Línea GND de la protoboard.
   * `IN` (Señal de Control) $\rightarrow$ **Pin Digital 8** del Arduino.
3. **Conexión del Cerrojo Solenoide 5V:**
   * Conecta un cable del solenoide a la línea $+5\text{V}$.
   * Conecta el otro cable del solenoide al terminal **NO (Normalmente Abierto)** del relé.
   * Conecta el terminal **COM (Común)** del relé a la línea **GND**.
   * **Colocación del Diodo 1N4007:** Conecta el diodo directamente en paralelo con las dos terminales del solenoide. El lado con la banda blanca/plateada debe ir conectado al cable positivo de 5V.
4. **Conexión de LEDs Indicadores:**
   * **LED Verde (Acceso Permitido):** Ánodo a Resistencia $220\Omega$ $\rightarrow$ **Pin Digital 12** de Arduino. Cátodo a GND.
   * **LED Rojo (Acceso Denegado):** Ánodo a Resistencia $220\Omega$ $\rightarrow$ **Pin Digital 11** de Arduino. Cátodo a GND.

---

## 5. Verificación y Pruebas Previas al Encendido

1. **Prueba de Voltaje Solar:** Mide con el multímetro la salida del módulo reductor LM2596S antes de conectar el TP4056. Debe marcar $5.0\text{V} \pm 0.1\text{V}$.
2. **Prueba de Continuidad y Polaridad:** Revisa que el positivo y negativo del relé, solenoide y batería no estén en cortocircuito.
3. **Carga de Código al Arduino:** Carga el archivo `.ino` correspondiente (`hardware/esp32_arduino_door.ino`).
4. **Prueba Serial Manual:** Abre el Monitor Serie de Arduino IDE a 9600 baudios y envía el comando `UNLOCK`. El relé debe conmutar con un "clic", el LED verde encenderse y el solenoide retrarse durante 5 segundos.

---

## 6. Solución de Problemas Comunes

| Problema | Causa Probable | Solución |
| :--- | :--- | :--- |
| **El Arduino se reinicia al activar el solenoide** | Caída de voltaje por alto consumo pico del solenoide | Conecta la alimentación del solenoide directamente a la salida de corriente alta del módulo USB dual/batería, compartiendo solo GND con el Arduino. |
| **El solenoide calienta en exceso** | Queda activo por tiempo prolongado | Verifica en el código que la señal del relé se apague tras un pulso de 3 a 5 segundos máximo. |
| **La batería 18650 no carga** | Voltaje de entrada al TP4056 insuficiente | Revisa que el panel solar esté recibiendo luz directa y que el LM2596S entregue exactamente 5V. |
| **El relé no conmuta al enviar `UNLOCK`** | Mala conexión en el pin 8 o masa (GND) no compartida | Verifica la masa común entre Arduino y el módulo de alimentación. |

---
*Documento preparado como guía técnica de ensamblado para el proyecto de reconocimiento facial y automatización sustentable.*
