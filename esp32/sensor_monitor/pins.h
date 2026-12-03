#ifndef RICEGUARD_PINS_H
#define RICEGUARD_PINS_H

// Wiring (3V3 rail on breadboard +):
//   ESP32 GND → breadboard −
//   ESP32 3V3 → breadboard +
//   IR VCC→+, GND→−, OUT→G14
//   Buzzer VCC→+, GND→−, I/O→G15
#define IR_USE_ANALOG 0

#define PIN_PIR 13
#if IR_USE_ANALOG
#define PIN_INSECT 34
#else
#define PIN_INSECT 14
#endif
#define PIN_BUZZER 15
#define PIN_LED 2

// SG90 servo — use G4 (reliable PWM):
//   Brown/Black → ESP32 GND
//   Red         → 5V (VIN/USB 5V or external 5V; NOT 3.3V)
//   Orange      → G4
#define PIN_SERVO 4

#endif
