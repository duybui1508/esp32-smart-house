#include <IRremote.hpp>
#include <SoftwareSerial.h>

SoftwareSerial esp(11, 10);   // RX=11, TX=10

#define IR_PIN    3
#define RELAY_PIN 7
#define RELAY_ON  HIGH        // KY-019 kich muc HIGH
#define RELAY_OFF LOW

uint16_t raw[170];

void sendFan(uint16_t c) {               // 7 khung lien mach nhu remote
  int k = 0;
  for (int rep = 0; rep < 7; rep++) {
    for (int b = 11; b >= 0; b--) {
      bool one = (c >> b) & 1;
      raw[k++] = one ? 1230 : 400;
      if (b > 0)        raw[k++] = one ? 470 : 1320;
      else if (rep < 6) raw[k++] = 7270;
    }
  }
  IrSender.sendRaw(raw, k, 38);
}

void setup() {
  esp.begin(9600);
  IrSender.begin(IR_PIN);
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, RELAY_OFF);
}

void loop() {
  if (!esp.available()) return;
  String cmd = esp.readStringUntil('\n');
  cmd.trim();

  if      (cmd == "FAN_POWER") sendFan(0xD81);
  else if (cmd == "FAN_TIMER") sendFan(0xD82);
  else if (cmd == "FAN_MODE")  sendFan(0xD84);
  else if (cmd == "FAN_SPEED") sendFan(0xD88);
  else if (cmd == "LIGHT_ON")  digitalWrite(RELAY_PIN, RELAY_ON);
  else if (cmd == "LIGHT_OFF") digitalWrite(RELAY_PIN, RELAY_OFF);
  else { esp.println("UNKNOWN " + cmd); return; }

  esp.println("OK " + cmd);
}