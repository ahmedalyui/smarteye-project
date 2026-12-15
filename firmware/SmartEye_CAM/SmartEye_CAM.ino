/*
 * ============================================================================
 *  SmartEye_CAM.ino  -  firmware for the ESP32-CAM (AI-Thinker board)
 * ============================================================================
 *  What this program does (in plain words):
 *    1. Joins your WiFi network (use your PHONE HOTSPOT, set to 2.4 GHz).
 *    2. Starts a tiny web server so the laptop can ask for pictures:
 *         http://<camera-ip>/          -> a simple live-view web page
 *         http://<camera-ip>/capture   -> one JPEG photo   (used by smart_eye.py)
 *         http://<camera-ip>:81/stream -> continuous video (MJPEG)
 *         http://<camera-ip>/flash?on=1  (or on=0) -> turn the white flash LED on/off
 *    3. Prints its IP address in the Serial Monitor (115200 baud).
 *
 *  The camera does NOT run any AI. It is the "eye" + WiFi link.
 *  The laptop is the "brain" (YOLO object detection + decision rules).
 *
 *  Arduino IDE settings:
 *    Board:  "AI Thinker ESP32-CAM"   (install "esp32 by Espressif Systems")
 *    Port:   /dev/ttyUSB0 on Ubuntu, COMx on Windows (via the ESP32-CAM-MB)
 *  If upload fails with "Failed to connect": hold the IO0 button on the
 *  ESP32-CAM-MB, press and release RST on the camera board, release IO0, retry.
 * ============================================================================
 */

#include "esp_camera.h"
#include "esp_http_server.h"
#include <WiFi.h>
#include <ESPmDNS.h>

// ---------------------------------------------------------------------------
// 1) YOUR WIFI  - change these two lines (phone hotspot recommended)
//    The ESP32 only works with 2.4 GHz WiFi, NOT 5 GHz.
// ---------------------------------------------------------------------------
const char *WIFI_SSID = "SmartEye";
const char *WIFI_PASSWORD = "12345678";

// The camera will also answer at http://smarteye.local (if your network allows it)
const char *HOSTNAME = "smarteye";

// ---------------------------------------------------------------------------
// 2) Pin map of the AI-Thinker ESP32-CAM (do not change)
// ---------------------------------------------------------------------------
#define PWDN_GPIO_NUM 32
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM 0
#define SIOD_GPIO_NUM 26
#define SIOC_GPIO_NUM 27
#define Y9_GPIO_NUM 35
#define Y8_GPIO_NUM 34
#define Y7_GPIO_NUM 39
#define Y6_GPIO_NUM 36
#define Y5_GPIO_NUM 21
#define Y4_GPIO_NUM 19
#define Y3_GPIO_NUM 18
#define Y2_GPIO_NUM 5
#define VSYNC_GPIO_NUM 25
#define HREF_GPIO_NUM 23
#define PCLK_GPIO_NUM 22

#define FLASH_LED_PIN 4   // the bright white LED (HIGH = on)
#define STATUS_LED_PIN 33 // the small red LED on the back (LOW = on)

httpd_handle_t mainServer = NULL;   // port 80: page, capture, flash
httpd_handle_t streamServer = NULL; // port 81: video stream

// ---------------------------------------------------------------------------
// 3) Camera setup
// ---------------------------------------------------------------------------
bool startCamera() {
  camera_config_t config = {};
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
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.grab_mode = CAMERA_GRAB_LATEST; // always send the newest picture

  if (psramFound()) {
    // Normal case: the AI-Thinker board has 4 MB of extra memory (PSRAM)
    config.frame_size = FRAMESIZE_VGA; // 640 x 480: good balance of speed and detail
    config.jpeg_quality = 12;          // 10 = better quality, 20 = smaller/faster
    config.fb_count = 2;
    config.fb_location = CAMERA_FB_IN_PSRAM;
  } else {
    // Fallback for boards without PSRAM
    config.frame_size = FRAMESIZE_QVGA; // 320 x 240
    config.jpeg_quality = 15;
    config.fb_count = 1;
    config.fb_location = CAMERA_FB_IN_DRAM;
  }

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Camera init FAILED (error 0x%x). Check the ribbon cable!\n", err);
    return false;
  }

  // Image orientation. On this board the picture came out upside down,
  // so both are 1 (= rotate 180 degrees). Set both to 0 to undo.
  sensor_t *s = esp_camera_sensor_get();
  s->set_vflip(s, 1);
  s->set_hmirror(s, 1);
  return true;
}

// ---------------------------------------------------------------------------
// 4) Web pages / endpoints
// ---------------------------------------------------------------------------
static const char INDEX_HTML[] = R"rawliteral(
<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SmartEye camera</title>
<style>body{font-family:sans-serif;background:#0f172a;color:#e2e8f0;text-align:center;margin:0;padding:16px}
img{max-width:100%;border-radius:12px;border:2px solid #334155}
a{color:#38bdf8;margin:0 8px}</style></head>
<body><h2>SmartEye ESP32-CAM</h2>
<img id="v" alt="live video">
<p><a href="/capture" target="_blank">Single photo</a>
<a href="#" onclick="fetch('/flash?on=1');return false">Flash ON</a>
<a href="#" onclick="fetch('/flash?on=0');return false">Flash OFF</a></p>
<script>document.getElementById('v').src = location.protocol + '//' + location.hostname + ':81/stream';</script>
</body></html>
)rawliteral";

// GET /  -> live view page
static esp_err_t indexHandler(httpd_req_t *req) {
  httpd_resp_set_type(req, "text/html");
  return httpd_resp_send(req, INDEX_HTML, HTTPD_RESP_USE_STRLEN);
}

// GET /capture  -> one JPEG photo
static esp_err_t captureHandler(httpd_req_t *req) {
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) {
    httpd_resp_send_500(req);
    return ESP_FAIL;
  }
  httpd_resp_set_type(req, "image/jpeg");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  esp_err_t res = httpd_resp_send(req, (const char *)fb->buf, fb->len);
  esp_camera_fb_return(fb);
  return res;
}

// GET /flash?on=1  -> flash LED on, ?on=0 -> off
static esp_err_t flashHandler(httpd_req_t *req) {
  char query[32] = {0};
  char value[8] = {0};
  if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK &&
      httpd_query_key_value(query, "on", value, sizeof(value)) == ESP_OK) {
    digitalWrite(FLASH_LED_PIN, atoi(value) ? HIGH : LOW);
  }
  httpd_resp_set_type(req, "text/plain");
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
  return httpd_resp_send(req, "OK", HTTPD_RESP_USE_STRLEN);
}

// GET :81/stream  -> endless MJPEG video (a series of JPEGs)
#define PART_BOUNDARY "smarteyeframeboundary"
static const char *STREAM_TYPE = "multipart/x-mixed-replace;boundary=" PART_BOUNDARY;
static const char *STREAM_BOUNDARY = "\r\n--" PART_BOUNDARY "\r\n";
static const char *STREAM_PART = "Content-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";

static esp_err_t streamHandler(httpd_req_t *req) {
  char partHeader[64];
  esp_err_t res = httpd_resp_set_type(req, STREAM_TYPE);
  if (res != ESP_OK) return res;
  httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");

  while (true) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
      res = ESP_FAIL;
      break;
    }
    size_t headerLen = snprintf(partHeader, sizeof(partHeader), STREAM_PART, (unsigned)fb->len);
    res = httpd_resp_send_chunk(req, STREAM_BOUNDARY, strlen(STREAM_BOUNDARY));
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, partHeader, headerLen);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    if (res != ESP_OK) break; // the viewer closed the connection
  }
  return res;
}

static void addRoute(httpd_handle_t server, const char *uri, esp_err_t (*handler)(httpd_req_t *)) {
  httpd_uri_t route = {};
  route.uri = uri;
  route.method = HTTP_GET;
  route.handler = handler;
  route.user_ctx = NULL;
  httpd_register_uri_handler(server, &route);
}

void startWebServers() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.server_port = 80;
  if (httpd_start(&mainServer, &config) == ESP_OK) {
    addRoute(mainServer, "/", indexHandler);
    addRoute(mainServer, "/capture", captureHandler);
    addRoute(mainServer, "/flash", flashHandler);
  }

  config.server_port = 81; // the video stream gets its own server
  config.ctrl_port += 1;   // each server needs a different control port
  if (httpd_start(&streamServer, &config) == ESP_OK) {
    addRoute(streamServer, "/stream", streamHandler);
  }
}

// ---------------------------------------------------------------------------
// 5) WiFi
// ---------------------------------------------------------------------------
void connectWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false); // keeps video smooth
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("Connecting to WiFi \"%s\"", WIFI_SSID);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
    digitalWrite(STATUS_LED_PIN, !digitalRead(STATUS_LED_PIN)); // blink while waiting
    if (millis() - start > 20000) { // 20 s timeout -> restart and try again
      Serial.println("\nWiFi failed. Is the hotspot ON and set to 2.4 GHz? Restarting...");
      ESP.restart();
    }
  }
  digitalWrite(STATUS_LED_PIN, LOW); // red LED stays on = connected
  Serial.println("\nWiFi connected!");
}

// ---------------------------------------------------------------------------
// 6) Arduino entry points
// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
  Serial.println("\n\n=== SmartEye ESP32-CAM starting ===");
  pinMode(FLASH_LED_PIN, OUTPUT);
  digitalWrite(FLASH_LED_PIN, LOW);
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, HIGH); // off

  if (!startCamera()) {
    delay(3000);
    ESP.restart();
  }
  connectWiFi();
  startWebServers();
  if (MDNS.begin(HOSTNAME)) MDNS.addService("http", "tcp", 80);

  String ip = WiFi.localIP().toString();
  Serial.println("--------------------------------------------------");
  Serial.println("Camera ready! Put ONE of these in laptop/config.py:");
  Serial.println("  CAMERA_SOURCE = \"http://" + ip + "/capture\"");
  Serial.println("  CAMERA_SOURCE = \"http://" + ip + ":81/stream\"");
  Serial.println("Live view in a browser:  http://" + ip + "/");
  Serial.println("(or try http://" + String(HOSTNAME) + ".local/)");
  Serial.println("--------------------------------------------------");
}

void loop() {
  // Everything runs inside the web server. We only watch the WiFi link here.
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi lost - reconnecting...");
    connectWiFi();
  }
  delay(2000);
}
