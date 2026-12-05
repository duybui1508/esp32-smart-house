# ESP32 Smart House — Voice Control

A Vietnamese voice assistant on a PC that controls home devices through an ESP32 and an Arduino Uno.

Say *"bật quạt"* and the assistant answers *"Oke, em bật quạt rồi"* and switches the fan on.

## How it works

```
PC (tro_ly.py)  --HTTP over Wi-Fi-->  ESP32 master  --UART 9600-->  Arduino Uno slave
 speech -> command                    web server, OLED              IR LED -> fan
 Vietnamese TTS reply                 mDNS smarthouse.local         relay  -> light
```

- **tro_ly.py (PC):** listens through the microphone, recognizes Vietnamese speech (Google Speech Recognition), matches the command and replies with Microsoft Edge TTS (gTTS as fallback). It can also play songs on YouTube and switch both the PC and the ESP32 to another Wi-Fi network.
- **esp32master:** HTTP server with `/cmd`, `/show` and `/wifi` endpoints, found on the LAN as `smarthouse.local`. Shows Wi-Fi status, device states and the song playing on a 0.96" SSD1306 OLED. Reconnects automatically between two Wi-Fi networks.
- **arduinoslave:** receives commands from the ESP32 over serial, sends raw IR frames to the fan (power, speed, timer, mode) and drives a KY-019 relay for the light. Replies `OK <cmd>` to confirm.

## Hardware

ESP32 Dev Module, Arduino Uno, IR LED, KY-019 relay module, SSD1306 OLED (I2C), PC with microphone and speaker.

| Link | Pins |
| --- | --- |
| ESP32 UART2 ↔ Uno SoftwareSerial | ESP32 RX16 / TX17 ↔ Uno TX10 / RX11 |
| OLED | ESP32 SCL 22, SDA 21 |
| IR LED | Uno D3 |
| Relay | Uno D7 |

## Voice commands (Vietnamese)

| Say | Action |
| --- | --- |
| bật / tắt quạt | Fan on / off |
| tăng tốc quạt, hẹn giờ, chế độ gió | Fan speed, timer, mode |
| bật / tắt đèn | Light on / off |
| mở bài ... / youtube ... | Play the first YouTube result |
| tạm dừng, tiếp tục, tắt nhạc | Media control |
| chuyển mạng ... | Switch PC and ESP32 to another Wi-Fi |

## Setup

1. Copy `esp32master/secrets.example.h` to `esp32master/secrets.h` and fill in your Wi-Fi networks.
2. Flash `esp32master` (libraries: U8g2) and `arduinoslave` (library: IRremote) with Arduino IDE.
3. On the PC: `pip install -r requirements.txt`, set `NETWORKS` in `tro_ly.py` to the same network names, then run `python tro_ly.py`.

## Status

Work in progress. Next: more devices over IR (TV, air conditioner) and sensors.
