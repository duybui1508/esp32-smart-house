#include <WiFi.h>
#include <ESPmDNS.h>
#include <WebServer.h>
#include <U8g2lib.h>
#include <Wire.h>

HardwareSerial Uno(2);              // RX=16, TX=17
WebServer server(80);
U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE, 22, 21);

bool fanOn = false, lightOn = false;
String nowPlaying = "";
int pendingNet = -1;                // mang can chuyen sang (do Python yeu cau)

// ---------------- WIFI ----------------
struct Net { const char* ssid; const char* pass; };
#include "secrets.h"                // WIFI_SSID_1, WIFI_PASS_1, WIFI_SSID_2, WIFI_PASS_2
Net nets[] = {
  {WIFI_SSID_1, WIFI_PASS_1},       // uu tien 1
  {WIFI_SSID_2, WIFI_PASS_2},       // du phong
};
const int N_NETS = sizeof(nets) / sizeof(nets[0]);

bool connectTo(int i) {
  Serial.printf("Thu ket noi %s", nets[i].ssid);
  WiFi.disconnect();
  delay(200);
  WiFi.begin(nets[i].ssid, nets[i].pass);
  for (int k = 0; k < 20 && WiFi.status() != WL_CONNECTED; k++) { delay(500); Serial.print("."); }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\nWiFi: %s\nIP: %s\n", nets[i].ssid, WiFi.localIP().toString().c_str());
    MDNS.end();
    MDNS.begin("smarthouse");                 // ten: smarthouse.local
    MDNS.addService("http", "tcp", 80);
    return true;
  }
  Serial.println(" khong duoc");
  return false;
}

bool connectWiFi() {
  for (int i = 0; i < N_NETS; i++) if (connectTo(i)) return true;
  return false;
}

// ---------------- MAN HINH ----------------
void drawScreen() {
  char line[32];
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  if (WiFi.status() == WL_CONNECTED) {
    snprintf(line, sizeof(line), "%.12s %ddBm", WiFi.SSID().c_str(), WiFi.RSSI());
    u8g2.drawStr(0, 10, line);
    u8g2.drawStr(0, 21, WiFi.localIP().toString().c_str());
  } else {
    u8g2.drawStr(0, 10, "WiFi: mat ket noi");
  }
  u8g2.drawHLine(0, 25, 128);
  u8g2.drawStr(0, 37, fanOn ? "Quat: BAT" : "Quat: TAT");
  u8g2.drawStr(0, 48, lightOn ? "Den : BAT" : "Den : TAT");
  String np = nowPlaying.length() ? nowPlaying.substring(0, 15) : "--";
  u8g2.drawStr(0, 60, ("Phat: " + np).c_str());
  u8g2.sendBuffer();
}

// ---------------- GIAO TIEP UNO ----------------
String sendToUno(String cmd) {
  while (Uno.available()) Uno.read();
  Uno.println(cmd);
  Serial.println(">> Uno: " + cmd);
  unsigned long t = millis();
  while (millis() - t < 1500) {
    if (Uno.available()) {
      String rep = Uno.readStringUntil('\n');
      rep.trim();
      Serial.println("<< Uno: " + rep);
      return rep;
    }
  }
  return "TIMEOUT";
}

// ---------------- WEB SERVER ----------------
void handleCmd() {
  if (!server.hasArg("c")) { server.send(400, "text/plain", "Thieu ?c="); return; }
  String cmd = server.arg("c");
  String rep;

  if (cmd == "PING") {
    rep = "OK PING";
  } else if (cmd == "FAN_ON") {
    rep = fanOn ? "OK FAN_ON" : sendToUno("FAN_POWER");
    if (rep.startsWith("OK")) fanOn = true;
  } else if (cmd == "FAN_OFF") {
    rep = !fanOn ? "OK FAN_OFF" : sendToUno("FAN_POWER");
    if (rep.startsWith("OK")) fanOn = false;
  } else if (cmd == "FAN_POWER") {
    rep = sendToUno("FAN_POWER");
    if (rep.startsWith("OK")) fanOn = !fanOn;
  } else if (cmd == "FAN_SPEED" || cmd == "FAN_TIMER" || cmd == "FAN_MODE") {
    rep = sendToUno(cmd);
  } else if (cmd == "LIGHT_ON" || cmd == "LIGHT_OFF") {
    rep = sendToUno(cmd);
    if (rep.startsWith("OK")) lightOn = (cmd == "LIGHT_ON");
  } else {
    rep = "UNKNOWN " + cmd;
  }

  drawScreen();
  server.send(200, "text/plain", rep);
}

void handleShow() {
  nowPlaying = server.hasArg("t") ? server.arg("t") : "";
  drawScreen();
  server.send(200, "text/plain", "OK");
}

void handleWifi() {                         // /wifi?ssid=Ten mang
  String want = server.arg("ssid");
  want.toLowerCase();
  for (int i = 0; i < N_NETS; i++) {
    String n = nets[i].ssid;
    n.toLowerCase();
    if (n == want) {
      pendingNet = i;
      server.send(200, "text/plain", "OK WIFI " + String(nets[i].ssid));
      return;
    }
  }
  server.send(200, "text/plain", "NOTFOUND");
}

// ---------------- SETUP / LOOP ----------------
void setup() {
  Serial.begin(115200);
  Uno.begin(9600, SERIAL_8N1, 16, 17);
  u8g2.begin();

  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  u8g2.drawStr(0, 10, "Dang ket noi WiFi...");
  u8g2.sendBuffer();

  WiFi.mode(WIFI_STA);
  while (!connectWiFi()) delay(2000);

  server.on("/cmd", handleCmd);
  server.on("/show", handleShow);
  server.on("/wifi", handleWifi);
  server.begin();
  drawScreen();
}

void loop() {
  server.handleClient();

  if (pendingNet >= 0) {                    // Python yeu cau doi mang
    int i = pendingNet;
    pendingNet = -1;
    delay(300);                             // cho tra loi Python xong
    if (!connectTo(i)) connectWiFi();       // khong vao duoc thi quay ve mang khac
    drawScreen();
  }

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Mat WiFi, ket noi lai...");
    connectWiFi();
    drawScreen();
  }

  static unsigned long last = 0;
  if (millis() - last > 5000) { last = millis(); drawScreen(); }
}