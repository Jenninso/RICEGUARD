#include "esp_camera.h"
#include "img_converters.h"
#include <WiFi.h>
#include <HTTPClient.h>

WiFiServer liveServer(81);
WiFiClient liveClient;
bool liveReady = false;
bool jpegMode = false;
unsigned long lastFrameMs = 0;
unsigned long lastBeatMs = 0;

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
const char* DEVICE_CODE = "ESP32-CAM-001";
const char* DEVICE_API_KEY = "change-this-device-api-key";

#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

void fillCameraPins(camera_config_t & config) {
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sscb_sda = SIOD_GPIO_NUM;
  config.pin_sscb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.frame_size = FRAMESIZE_QVGA;
  config.fb_count = psramFound() ? 2 : 1;
  config.grab_mode = CAMERA_GRAB_LATEST;
  config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
}

void tweakSensor() {
  sensor_t * sensor = esp_camera_sensor_get();
  if (!sensor) return;
  Serial.print("Sensor PID 0x");
  Serial.println(sensor->id.PID, HEX);
  if (sensor->id.PID == OV3660_PID) {
    sensor->set_vflip(sensor, 1);
    sensor->set_brightness(sensor, 1);
    sensor->set_saturation(sensor, -2);
    sensor->set_sharpness(sensor, 2);
    sensor->set_contrast(sensor, 1);
  }
}

void startCamera() {
  camera_config_t config;
  fillCameraPins(config);
  Serial.print("PSRAM ");
  Serial.println(ESP.getPsramSize());
  config.frame_size = FRAMESIZE_QVGA;
  config.xclk_freq_hz = 10000000;
  config.pixel_format = PIXFORMAT_RGB565;
  config.jpeg_quality = 12;
  config.fb_count = psramFound() ? 2 : 1;
  config.grab_mode = CAMERA_GRAB_LATEST;
  config.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
  if (esp_camera_init(&config) != ESP_OK) {
    Serial.println("Camera init failed");
    return;
  }
  tweakSensor();
  jpegMode = false;
  Serial.println("Using fast QVGA preview");
}


void captureAndUpload() {
  camera_fb_t * stale = esp_camera_fb_get();
  if (stale) esp_camera_fb_return(stale);
  delay(80);
  camera_fb_t * fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("Capture failed: no frame");
    return;
  }
  Serial.print("Frame bytes ");
  Serial.println(fb->len);
  uint8_t * jpg = NULL;
  size_t jpgLen = 0;
  bool ok = false;
  if (fb->format == PIXFORMAT_JPEG) {
    jpg = (uint8_t *) malloc(fb->len);
    if (jpg) {
      memcpy(jpg, fb->buf, fb->len);
      jpgLen = fb->len;
      ok = true;
    }
  } else {
    ok = frame2jpg(fb, 70, &jpg, &jpgLen);
  }
  esp_camera_fb_return(fb);
  if (!ok || !jpg) {
    Serial.println("JPEG convert failed");
    if (jpg) free(jpg);
    return;
  }
  uint8_t * image = jpg;
  size_t imageLen = jpgLen;
  HTTPClient http;
  String url = apiBase + "/api/device/images";
  http.setTimeout(15000);
  http.useHTTP10(true);
  http.begin(url);
  String boundary = "RiceGuardBoundary";
  http.addHeader("Content-Type", "multipart/form-data; boundary=" + boundary);
  String head = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"api_key\"\r\n\r\n" + String(DEVICE_API_KEY) + "\r\n";
  head += "--" + boundary + "\r\nContent-Disposition: form-data; name=\"device_code\"\r\n\r\n" + String(DEVICE_CODE) + "\r\n";
  head += "--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"capture.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n";
  String tail = "\r\n--" + boundary + "--\r\n";
  int total = head.length() + imageLen + tail.length();
  uint8_t* body = (uint8_t*) malloc(total);
  if (!body) {
    free(jpg);
    return;
  }
  memcpy(body, head.c_str(), head.length());
  memcpy(body + head.length(), image, imageLen);
  memcpy(body + head.length() + imageLen, tail.c_str(), tail.length());
  int uploadCode = http.POST(body, total);
  Serial.print("Upload ");
  Serial.println(uploadCode);
  Serial.println(http.getString());
  free(body);
  free(jpg);
  http.end();
}

bool connectToAvailableWifi() {
  while (WiFi.status() != WL_CONNECTED) {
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
      delay(3000);
      continue;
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
      Serial.print(".");
    }
    Serial.println();
    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("That WiFi did not accept the camera");
      WiFi.disconnect();
      delay(1000);
    }
  }
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println();
  Serial.println("RiceGuard camera starting");
  startCamera();
  Serial.println("Camera ready");
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  connectToAvailableWifi();
  Serial.println();
  Serial.print("Connected, IP ");
  Serial.println(WiFi.localIP());
  registerDevice();
  liveServer.begin();
  Serial.print("Live view http://");
  Serial.print(WiFi.localIP());
  Serial.println(":81/stream");
  Serial.println("Open that URL on the same Wi-Fi. Sensor board has no stream.");
}

bool copySquare(camera_fb_t * fb, uint8_t ** crop, int * side) {
  if (!fb || fb->format != PIXFORMAT_RGB565 || fb->width < 8 || fb->height < 8) return false;
  int nextSide = fb->width < fb->height ? fb->width : fb->height;
  nextSide &= ~1;
  int x0 = (fb->width - nextSide) / 2;
  int y0 = (fb->height - nextSide) / 2;
  size_t cropLen = (size_t) nextSide * nextSide * 2;
  uint8_t * buffer = (uint8_t *) malloc(cropLen);
  if (!buffer) return false;
  for (int y = 0; y < nextSide; y++) {
    memcpy(buffer + (size_t) y * nextSide * 2, fb->buf + ((size_t) (y0 + y) * fb->width + x0) * 2, nextSide * 2);
  }
  *crop = buffer;
  *side = nextSide;
  return true;
}

void acceptLiveClient() {
  WiFiClient incoming = liveServer.available();
  if (!incoming) return;
  if (liveClient) liveClient.stop();
  liveClient = incoming;
  liveClient.setNoDelay(true);
  liveReady = false;
  unsigned long start = millis();
  while (liveClient.connected() && millis() - start < 400) {
    if (!liveClient.available()) {
      delay(1);
      continue;
    }
    String line = liveClient.readStringUntil('\n');
    if (line.length() <= 1) break;
  }
  liveClient.print("HTTP/1.1 200 OK\r\n");
  liveClient.print("Access-Control-Allow-Origin: *\r\n");
  liveClient.print("Cache-Control: no-cache, no-store, must-revalidate\r\n");
  liveClient.print("Content-Type: multipart/x-mixed-replace; boundary=riceframe\r\n\r\n");
  liveReady = true;
  Serial.println("Live viewer connected");
}

void sendLiveFrame() {
  if (!liveReady || !liveClient || !liveClient.connected()) {
    if (liveReady) Serial.println("Live viewer disconnected");
    liveReady = false;
    return;
  }
  camera_fb_t * fb = esp_camera_fb_get();
  if (!fb) return;
  uint8_t * crop = NULL;
  int side = 0;
  bool copied = copySquare(fb, &crop, &side);
  esp_camera_fb_return(fb);
  if (!copied) return;
  uint8_t * jpg = NULL;
  size_t jpgLen = 0;
  bool ok = fmt2jpg(crop, (size_t) side * side * 2, side, side, PIXFORMAT_RGB565, 62, &jpg, &jpgLen);
  free(crop);
  if (!ok || !jpg) return;
  liveClient.print("--riceframe\r\nContent-Type: image/jpeg\r\nContent-Length: ");
  liveClient.print(jpgLen);
  liveClient.print("\r\n\r\n");
  size_t sent = 0;
  while (sent < jpgLen && liveClient.connected()) {
    size_t n = liveClient.write(jpg + sent, jpgLen - sent);
    if (!n) break;
    sent += n;
  }
  liveClient.print("\r\n");
  free(jpg);
  if (sent != jpgLen) {
    liveClient.stop();
    liveReady = false;
    return;
  }
  lastFrameMs = millis();
}

void registerDevice() {
  HTTPClient http;
  http.setTimeout(4000);
  http.useHTTP10(true);
  http.begin(apiBase + "/api/device/register");
  http.addHeader("Content-Type", "application/json");
  String body = String("{\"device_code\":\"") + DEVICE_CODE +
                "\",\"device_name\":\"Rice Field Camera 1\",\"api_key\":\"" + DEVICE_API_KEY +
                "\",\"ip_address\":\"" + WiFi.localIP().toString() + "\"}";
  int code = http.POST(body);
  Serial.print("Register ");
  Serial.println(code);
  http.end();
}

void heartbeat() {
  HTTPClient http;
  http.setTimeout(liveReady ? 400 : 1200);
  http.useHTTP10(true);
  http.begin(apiBase + "/api/device/heartbeat");
  http.addHeader("Content-Type", "application/json");
  String body = String("{\"device_code\":\"") + DEVICE_CODE + "\",\"api_key\":\"" + DEVICE_API_KEY +
                "\",\"ip_address\":\"" + WiFi.localIP().toString() +
                "\",\"camera_status\":\"ACTIVE\",\"wifi_status\":\"CONNECTED\",\"client\":\"camera\"}";
  int code = http.POST(body);
  String response = http.getString();
  http.end();
  Serial.print("Heartbeat ");
  Serial.print(code);
  Serial.print(" ");
  Serial.println(response);
  if (response.indexOf("\"CAPTURE\"") >= 0) captureAndUpload();
}

void loop() {
  acceptLiveClient();
  sendLiveFrame();
  if (millis() - lastBeatMs >= 2000) {
    lastBeatMs = millis();
    heartbeat();
  }
}
