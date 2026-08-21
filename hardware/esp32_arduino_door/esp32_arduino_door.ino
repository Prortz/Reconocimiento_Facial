
const int RELAY_PIN = 8;  // Módulo Relé 5V
const int LED_PIN_A = 11; // Pata Larga del LED RGB (con resistencia 220Ω)

bool isUnlocked = false;

// Función corregida: Acepta 1 solo parámetro bool
void setLEDState(bool encendido) {
  digitalWrite(LED_PIN_A, encendido ? HIGH : LOW);
}

void setup() {
  Serial.begin(9600);

  pinMode(RELAY_PIN, OUTPUT);
  pinMode(LED_PIN_A, OUTPUT);

  // Estado Inicial (Standby / Bloqueado):
  digitalWrite(RELAY_PIN, LOW);
  setLEDState(true); // Encender LED en Standby

  Serial.println("SMART_DOOR_HARDWARE_READY");
}

void loop() {
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim();

    if (command == "UNLOCK") {
      unlockDoor();
    } else if (command == "LOCK") {
      lockDoor();
    } else if (command == "DENIED") {
      accessDenied();
    } else if (command == "STATUS") {
      if (isUnlocked) {
        Serial.println("STATUS:UNLOCKED");
      } else {
        Serial.println("STATUS:LOCKED");
      }
    }
  }
}

void unlockDoor() {
  Serial.println("DOOR_UNLOCKED_TRIGGERED");
  isUnlocked = true;

  // Acceso Concedido: Relé ON + Mantiene el LED ON
  digitalWrite(RELAY_PIN, HIGH);
  setLEDState(true);

  delay(5000); // Mantiene activo por 5 segundos

  lockDoor();
}

void lockDoor() {
  // Estado Bloqueado: Relé OFF + LED ON
  digitalWrite(RELAY_PIN, LOW);
  setLEDState(true);
  isUnlocked = false;
  Serial.println("DOOR_LOCKED");
}

void accessDenied() {
  Serial.println("ACCESS_DENIED_TRIGGERED");
  // Acceso Denegado: Parpadea el LED 3 veces
  for (int i = 0; i < 3; i++) {
    setLEDState(false);
    delay(200);
    setLEDState(true);
    delay(200);
  }
  // Regresa a estado Standby (LED encendido)
  setLEDState(true);
}