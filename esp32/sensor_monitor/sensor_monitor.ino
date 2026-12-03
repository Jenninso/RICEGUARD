#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP32Servo.h>
#include "pins.h"

Servo panServo;
WiFiServer servoHttp(82);
int servoAngle = 90;    // commanded target
int servoCurrent = 90;  // actual horn position
const int SERVO_STEP = 30;
const int SERVO_MIN_ANGLE = 0;
const int SERVO_MAX_ANGLE = 180;
const int SERVO_DEG_PER_TICK = 1;          // 1° at a time
const unsigned long SERVO_TICK_MS = 35;    // ~29°/s — smooth, not abrupt
bool servoReady = false;

struct SavedWifi {
  const char* ssid;
  const char* password;
  const char* server;
};

SavedWifi savedNetworks[] = {
  {"Converge_2.4GHz_2AA7", "fMc7dA3u", "http://192.168.1.58:8010"},
  {"Converge_2.4GHz_5EAF", "fMc7dA3u", "http://192.168.1.58:8010"},
  {"THREAT", "12345678", "http://10.157.189.221:8010"},
};

String apiBase = "http://192.168.1.58:8010";
const char* DEVICE_CODE = "ESP32-SENSOR-001";
const char* DEVICE_API_KEY = "change-this-device-api-key";

bool monitoring = true;
bool wifiReady = false;
unsigned long lastWifiTry = 0;
unsigned long lastHeartbeat = 0;
unsigned long alarmStart = 0;
bool alarmOn = false;
int lastIrLevel = -1;
int irClearLevel = HIGH;
unsigned long lastTriggerAt = 0;
unsigned long pendingSince = 0;
bool pendingBlock = false;
bool needClearBeforeRetrigger = false;
uint32_t edgeCount = 0;
const unsigned long ALARM_MS = 3000;  // buzz 3s then stop (even if pin stuck)
const unsigned long TRIGGER_COOLDOWN_MS = 800;
const unsigned long IR_HOLD_MS = 50;
#if IR_USE_ANALOG
const int IR_ANALOG_DELTA = 400;  // change from idle ADC counts to count as detect
int irAnalogIdle = 0;
#endif

void buzzerOff() {
  digitalWrite(PIN_BUZZER, HIGH);
}

void buzzerOn() {
  digitalWrite(PIN_BUZZER, LOW);
}

void beep(int ms) {
  buzzerOn();
  delay(ms);
  buzzerOff();
}

int readIrRaw() {
#if IR_USE_ANALOG
  long sum = 0;
  for (int i = 0; i < 4; i++) sum += analogRead(PIN_INSECT);
  return (int)(sum / 4);
#else
  return digitalRead(PIN_INSECT);
#endif
}

bool irBlockedNow() {
#if IR_USE_ANALOG
  int v = readIrRaw();
  return abs(v - irAnalogIdle) >= IR_ANALOG_DELTA;
#else
  return digitalRead(PIN_INSECT) != irClearLevel;
#endif
}

void triggerAlarm(const char* why) {
  unsigned long now = millis();
  if (alarmOn) return;  // never extend / never stuck-on
  if (needClearBeforeRetrigger) return;
  if (now - lastTriggerAt < TRIGGER_COOLDOWN_MS) return;
  lastTriggerAt = now;
  edgeCount++;
  alarmOn = true;
  alarmStart = now;
  needClearBeforeRetrigger = true;  // must see beam clear before next buzz
  Serial.print("DETECT ");
  Serial.print(why);
  Serial.print(" edges=");
  Serial.println(edgeCount);
  if (monitoring && wifiReady) {
    String body = String("{\"device_code\":\"") + DEVICE_CODE +
                  "\",\"api_key\":\"" + DEVICE_API_KEY +
                  "\",\"sensor_type\":\"INSECT\",\"reading_value\":1,\"detected\":true}";
    // fire-and-forget style short post
    WiFiClient client;
    HTTPClient http;
    http.setConnectTimeout(1500);
    http.setTimeout(1500);
    if (http.begin(client, apiBase + "/api/sensor/readings")) {
      http.addHeader("Content-Type", "application/json");
      http.POST(body);
      http.end();
    }
  }
}

void connectWiFi() {
  lastWifiTry = millis();
  if (WiFi.status() == WL_CONNECTED) {
    wifiReady = true;
    return;
  }
  Serial.println("Scanning for WiFi...");
  int count = WiFi.scanNetworks();
  int bestRssi = -1000;
  int bestSaved = -1;
  String bestSsid = "";
  for (int i = 0; i < count; i++) {
    String ssid = WiFi.SSID(i);
    int rssi = WiFi.RSSI(i);
    if (ssid.length() == 0) continue;
    int match = -1;
    for (int n = 0; n < (int)(sizeof(savedNetworks) / sizeof(savedNetworks[0])); n++) {
      if (ssid == savedNetworks[n].ssid) match = n;
    }
    if (match < 0 && ssid.startsWith("THREAT")) match = -2;
    else if (match < 0 && ssid.startsWith("Converge_2.4")) match = -3;
    if (match == -1) continue;
    if (bestSsid.length() > 0 && rssi <= bestRssi) continue;
    bestRssi = rssi;
    bestSaved = match;
    bestSsid = ssid;
  }
  WiFi.scanDelete();
  if (bestSsid.length() == 0) {
    Serial.println("No known 2.4 GHz WiFi yet");
    wifiReady = false;
    return;
  }
  const char* password = "12345678";
  apiBase = "http://10.157.189.221:8010";
  if (bestSaved >= 0) {
    password = savedNetworks[bestSaved].password;
    apiBase = savedNetworks[bestSaved].server;
  } else if (bestSaved == -3) {
    password = "fMc7dA3u";
    apiBase = "http://192.168.1.58:8010";
  }
  Serial.print("Connecting to ");
  Serial.println(bestSsid);
  WiFi.begin(bestSsid.c_str(), password);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(500);
  }
  wifiReady = WiFi.status() == WL_CONNECTED;
  if (!wifiReady) {
    Serial.println("WiFi did not connect");
    WiFi.disconnect();
    return;
  }
  Serial.print("Connected, IP ");
  Serial.println(WiFi.localIP());
  delay(300);
}

int postJson(const String& path, const String& body, String* response) {
  if (!wifiReady) return -1;
  WiFiClient client;
  HTTPClient http;
  http.setConnectTimeout(2500);
  http.setTimeout(2500);
  if (!http.begin(client, apiBase + path)) return -1;
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  if (response && code > 0) *response = http.getString();
  http.end();
  Serial.print(path);
  Serial.print(" -> ");
  Serial.println(code);
  return code;
}

void registerDevice() {
  String body = String("{\"device_code\":\"") + DEVICE_CODE +
                "\",\"device_name\":\"Rice Field Sensor Node\",\"api_key\":\"" +
                DEVICE_API_KEY + "\",\"ip_address\":\"" + WiFi.localIP().toString() + "\"}";
  postJson("/api/device/register", body, nullptr);
}

void setupServoPwm() {
  // ESP32Servo picks a valid LEDC resolution (raw 16-bit @ 50Hz often fails silently).
  panServo.setPeriodHertz(50);
  panServo.attach(PIN_SERVO, 500, 2400);
  servoReady = true;
  servoCurrent = servoAngle;
  panServo.write(servoCurrent);
  Serial.print("Servo attached on G");
  Serial.println(PIN_SERVO);
}

void writeServo(int angle, bool logMove = true) {
  if (!servoReady) setupServoPwm();
  if (angle < SERVO_MIN_ANGLE) angle = SERVO_MIN_ANGLE;
  if (angle > SERVO_MAX_ANGLE) angle = SERVO_MAX_ANGLE;
  servoAngle = angle;  // ease toward this in serviceServoSmooth()
  if (logMove) {
    Serial.print("Servo G");
    Serial.print(PIN_SERVO);
    Serial.print(" target ");
    Serial.print(servoAngle);
    Serial.print(" deg (from ");
    Serial.print(servoCurrent);
    Serial.println(")");
  }
}

void serviceServoSmooth() {
  if (!servoReady) return;
  static unsigned long lastTick = 0;
  unsigned long now = millis();
  if (now - lastTick < SERVO_TICK_MS) return;
  lastTick = now;
  if (servoCurrent == servoAngle) return;
  if (servoCurrent < servoAngle) {
    servoCurrent += SERVO_DEG_PER_TICK;
    if (servoCurrent > servoAngle) servoCurrent = servoAngle;
  } else {
    servoCurrent -= SERVO_DEG_PER_TICK;
    if (servoCurrent < servoAngle) servoCurrent = servoAngle;
  }
  panServo.write(servoCurrent);
}

void waitServoArrive() {
  while (servoCurrent != servoAngle) {
    serviceServoSmooth();
    delay(1);
  }
}

void moveServoBy(int delta) {
  writeServo(servoAngle + delta);
}

void servoSelfTest() {
  if (!servoReady) setupServoPwm();
  Serial.println();
  Serial.println("======== SERVO HARDWARE TEST ========");
  Serial.println("Wire NOW:");
  Serial.println("  Orange/Yellow signal -> ESP32 G4");
  Serial.println("  Red                 -> 5V (not 3.3V)");
  Serial.println("  Brown/Black         -> GND (same as ESP32)");
  Serial.println("Slow sweep 0 -> 90 -> 180 -> 90 ...");
  int stops[] = {0, 90, 180, 90};
  for (int i = 0; i < 4; i++) {
    writeServo(stops[i]);
    waitServoArrive();
    delay(200);
  }
  Serial.println("Did the horn move slowly? If NO = power/wiring. If YES = dashboard/HTTP.");
  Serial.println("=====================================");
}

void replyServoHttp(WiFiClient& client, const String& body) {
  client.print("HTTP/1.1 200 OK\r\n");
  client.print("Access-Control-Allow-Origin: *\r\n");
  client.print("Access-Control-Allow-Methods: GET, OPTIONS\r\n");
  client.print("Content-Type: text/plain\r\n");
  client.print("Connection: close\r\n\r\n");
  client.print(body);
}

void serviceServoHttp() {
  WiFiClient client = servoHttp.available();
  if (!client) return;
  String req = client.readStringUntil('\r');
  while (client.available()) client.read();  // drain

  if (req.indexOf("OPTIONS") >= 0) {
    replyServoHttp(client, "ok");
    client.stop();
    return;
  }

  if (req.indexOf("GET /sweep") >= 0) {
    replyServoHttp(client, "sweep");
    client.stop();
    servoSelfTest();
    return;
  }

  int mark = req.indexOf("angle=");
  if (req.indexOf("GET /servo") >= 0 && mark >= 0) {
    int angle = req.substring(mark + 6).toInt();
    if (angle < 0) angle = 0;
    if (angle > 180) angle = 180;
    writeServo(angle);
    beep(30);
    replyServoHttp(client, String("angle=") + String(servoAngle));
    client.stop();
    Serial.print("HTTP servo -> ");
    Serial.println(servoAngle);
    return;
  }

  replyServoHttp(client, "use /servo?angle=90 or /sweep");
  client.stop();
}

int parseServoAngleFromJson(const String& json) {
  int i = json.indexOf("\"servo_angle\":");
  if (i < 0) return -1;
  i += 14;  // length of "servo_angle":
  while (i < (int)json.length() && (json[i] == ' ' || json[i] == '\t')) i++;
  int value = json.substring(i).toInt();
  if (value < 0 || value > 180) return -1;
  return value;
}

void applyHeartbeatCommands(const String& payload) {
  if (payload.indexOf("\"monitoring\":true") >= 0 || payload.indexOf("\"monitoring\": true") >= 0) monitoring = true;
  if (payload.indexOf("\"monitoring\":false") >= 0 || payload.indexOf("\"monitoring\": false") >= 0) monitoring = false;
  if (payload.indexOf("START_MONITORING") >= 0) monitoring = true;
  if (payload.indexOf("STOP_MONITORING") >= 0) monitoring = false;
  if ((payload.indexOf("\"alarm\":true") >= 0 || payload.indexOf("\"alarm\": true") >= 0) && !alarmOn && !needClearBeforeRetrigger) {
    alarmOn = true;
    alarmStart = millis();
    needClearBeforeRetrigger = true;
  }
  if (payload.indexOf("TEST_BUZZER") >= 0) beep(2000);
  if (payload.indexOf("TEST_LED") >= 0) {
    digitalWrite(PIN_LED, HIGH);
    delay(400);
    digitalWrite(PIN_LED, LOW);
  }
  if (payload.indexOf("TEST_SERVO") >= 0) {
    Serial.println("CMD TEST_SERVO");
    servoSelfTest();
  }

  // Dashboard Left/Right updates server angle; ESP always follows that angle.
  int target = parseServoAngleFromJson(payload);
  if (target >= 0 && target != servoAngle) {
    Serial.print("Follow dashboard angle ");
    Serial.println(target);
    writeServo(target);
    beep(40);  // short click = command received
  } else if (payload.indexOf("SERVO_LEFT") >= 0) {
    moveServoBy(-SERVO_STEP);
    beep(40);
  } else if (payload.indexOf("SERVO_RIGHT") >= 0) {
    moveServoBy(SERVO_STEP);
    beep(40);
  } else if (payload.indexOf("SERVO_CENTER") >= 0) {
    writeServo(90);
    beep(40);
  }
}

void sendHeartbeat() {
  String insect = alarmOn || irBlockedNow() ? "ALERT" : "NORMAL";
  String buzzer = alarmOn ? "ACTIVE" : "STANDBY";
  String led = alarmOn ? "ALERT" : (monitoring ? "MONITORING" : "STANDBY");
  // Do not send servo_angle to API — server/dashboard owns the target angle.
  String body = String("{\"device_code\":\"") + DEVICE_CODE +
                "\",\"api_key\":\"" + DEVICE_API_KEY +
                "\",\"ip_address\":\"" + WiFi.localIP().toString() +
                "\",\"camera_status\":\"N/A\",\"wifi_status\":\"CONNECTED\",\"client\":\"sensor\"" +
                ",\"insect_sensor_status\":\"" + insect +
                "\",\"pir_sensor_status\":\"N/A\"" +
                ",\"buzzer_status\":\"" + buzzer +
                "\",\"led_status\":\"" + led + "\"}";
  String payload;
  if (postJson("/api/device/heartbeat", body, &payload) > 0) {
    applyHeartbeatCommands(payload);
  }
  Serial.print("HB servo=");
  Serial.print(servoAngle);
  Serial.print(" ir=");
  Serial.println(readIrRaw());
}

void learnClearLevel() {
  delay(200);
#if IR_USE_ANALOG
  long sum = 0;
  for (int i = 0; i < 30; i++) {
    sum += analogRead(PIN_INSECT);
    delay(5);
  }
  irAnalogIdle = (int)(sum / 30);
  Serial.print("Analog idle=");
  Serial.println(irAnalogIdle);
#else
  int highVotes = 0;
  for (int i = 0; i < 30; i++) {
    if (digitalRead(PIN_INSECT) == HIGH) highVotes++;
    delay(5);
  }
  irClearLevel = (highVotes >= 15) ? HIGH : LOW;
  Serial.print("Digital clear level=");
  Serial.println(irClearLevel);
#endif
  lastIrLevel = readIrRaw();
}

void serviceIrOptical() {
  bool blocked = irBlockedNow();
  unsigned long now = millis();
  if (!blocked) {
    pendingBlock = false;
    needClearBeforeRetrigger = false;  // ready for next real detect
    return;
  }
  // Pin stuck HIGH/LOW "blocked" forever: buzz once, then stay silent until clear.
  if (needClearBeforeRetrigger || alarmOn) return;
  if (!pendingBlock) {
    pendingBlock = true;
    pendingSince = now;
  } else if (now - pendingSince >= IR_HOLD_MS) {
    triggerAlarm("ir-beam");
  }
}

void localIrTest(unsigned long ms) {
  Serial.println("=== LOCAL IR TEST ===");
  Serial.println("Cover the IR MODULE LENS (black sensor), NOT the ESP32-CAM.");
  Serial.println("Hold cover 1 second. Ignore buzzes from waving at the camera board.");
  uint32_t startEdges = edgeCount;
  unsigned long endAt = millis() + ms;
  unsigned long lastPrint = 0;
  while (millis() < endAt) {
    serviceIrOptical();
    if (alarmOn) {
      buzzerOn();
      digitalWrite(PIN_LED, HIGH);
      if (millis() - alarmStart >= 1200) alarmOn = false;
    } else {
      buzzerOff();
      digitalWrite(PIN_LED, LOW);
    }
    if (millis() - lastPrint > 200) {
      lastPrint = millis();
      Serial.print("G");
      Serial.print(PIN_INSECT);
      Serial.print("=");
      Serial.print(readIrRaw());
      Serial.print(" blocked=");
      Serial.print(irBlockedNow() ? 1 : 0);
      Serial.print(" edges=");
      Serial.println(edgeCount);
    }
    delay(2);
  }
  if (edgeCount == startEdges) {
    Serial.println("FAIL: IR lens did not change G14. Turn pot while COVERING the IR lens.");
    beep(60); delay(60); beep(60); delay(60); beep(60);
  } else {
    Serial.println("PASS: IR beam path OK");
    beep(250);
  }
  alarmOn = false;
  buzzerOff();
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println();
  Serial.println("RiceGuard IR fix build");
#if IR_USE_ANALOG
  Serial.println("Mode: ANALOG on G34 (wire AO)");
  analogReadResolution(12);
#else
  Serial.println("Mode: IR G14, buzzer G15, servo G4");
#endif

  pinMode(PIN_BUZZER, OUTPUT);
  buzzerOff();
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  pinMode(PIN_PIR, INPUT);

  // Servo FIRST — before WiFi/IR — so you can see motion immediately after upload.
  setupServoPwm();
  servoSelfTest();

#if !IR_USE_ANALOG
  pinMode(PIN_INSECT, INPUT_PULLUP);
#else
  pinMode(PIN_INSECT, INPUT);
#endif

  learnClearLevel();
  if (irBlockedNow()) {
    Serial.println("WARNING: IR reads BLOCKED at boot. Keep IR OUT on G14.");
    needClearBeforeRetrigger = true;
  }
  beep(100);

  WiFi.mode(WIFI_STA);
  connectWiFi();
  registerDevice();
  // Re-attach after WiFi (timers can glitch).
  panServo.detach();
  delay(50);
  setupServoPwm();
  writeServo(90);
  servoHttp.begin();
  Serial.println("Online.");
  Serial.print("Direct servo URL: http://");
  Serial.print(WiFi.localIP());
  Serial.println(":82/servo?angle=90");
  Serial.print("Sweep test URL:   http://");
  Serial.print(WiFi.localIP());
  Serial.println(":82/sweep");
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    wifiReady = false;
    if (millis() - lastWifiTry > 15000) connectWiFi();
  } else {
    wifiReady = true;
  }

  serviceServoHttp();
  serviceServoSmooth();
  serviceIrOptical();

  unsigned long now = millis();
  if (alarmOn && now - alarmStart >= ALARM_MS) alarmOn = false;

  if (alarmOn) {
    buzzerOn();
    digitalWrite(PIN_LED, HIGH);
  } else {
    buzzerOff();
    digitalWrite(PIN_LED, LOW);
  }

  if (now - lastHeartbeat > 1000) {
    lastHeartbeat = now;
    sendHeartbeat();
  }
  delay(2);
}
