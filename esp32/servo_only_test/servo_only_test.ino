// Minimal SG90 test — upload THIS alone if the full sketch still fails.
// Wiring:
//   Orange/Yellow -> G4
//   Red           -> 5V
//   Brown/Black   -> GND (shared with ESP32)
//
// Library: ESP32Servo
// After upload the arm MUST sweep. If it does not, the problem is power/wiring/servo.

#include <ESP32Servo.h>

Servo s;
const int PIN = 4;

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("servo_only_test on G4");
  s.setPeriodHertz(50);
  s.attach(PIN, 500, 2400);
}

void loop() {
  for (int a = 0; a <= 180; a += 30) {
    s.write(a);
    Serial.println(a);
    delay(400);
  }
  for (int a = 180; a >= 0; a -= 30) {
    s.write(a);
    Serial.println(a);
    delay(400);
  }
}
