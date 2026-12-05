import asyncio, os, re, json, ctypes, difflib, socket, subprocess, tempfile, webbrowser
import requests
import speech_recognition as sr
import edge_tts
import pygame
from gtts import gTTS
from unidecode import unidecode

ESP_HOST = "smarthouse.local"     # ten ESP32 tu dat (mDNS)
ESP_IP = "192.168.1.100"          # tu cap nhat khi tim thay ESP32
VOICE = "vi-VN-HoaiMyNeural"      # giong nu; giong nam: vi-VN-NamMinhNeural
NETWORKS = ["your-wifi-name", "backup-wifi-name"]   # phai trung voi danh sach trong secrets.h cua ESP32

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
PROFILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "edge_profile")
yt_proc = None

pygame.mixer.init()

# ---------------- GIONG NOI ----------------
def speak(text):
    print("AI:", text)
    clean = text.replace("+", " cộng ")          # ky tu dac biet de doc tron hon
    path = os.path.join(tempfile.gettempdir(), "tts.mp3")
    ok = False
    for attempt in range(2):                      # thu giong Microsoft truoc
        try:
            asyncio.run(edge_tts.Communicate(clean, VOICE).save(path))
            ok = True
            break
        except Exception as e:
            print(f"(Edge TTS loi lan {attempt + 1}: {e})")
            pygame.time.wait(800)
    if not ok:                                    # du phong: giong Google
        try:
            gTTS(clean, lang="vi").save(path)
            ok = True
            print("(Dung giong Google du phong)")
        except Exception as e:
            print(f"(gTTS loi: {e})")
    if not ok:
        print("(Khong doc duoc, chi hien chu)")
        return
    pygame.mixer.music.load(path)
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        pygame.time.wait(100)
    pygame.mixer.music.unload()
# ---------------- ESP32 ----------------
def resolve_esp():
    global ESP_IP
    try:
        ESP_IP = socket.gethostbyname(ESP_HOST)
        print("ESP32 IP:", ESP_IP)
        return True
    except socket.gaierror:
        return False

def send_esp(cmd):
    try:
        r = requests.get(f"http://{ESP_IP}/cmd", params={"c": cmd}, timeout=3)
        return r.text.strip()
    except requests.RequestException:
        return "ERROR"

def show_esp(text):
    try:
        requests.get(f"http://{ESP_IP}/show", params={"t": unidecode(text)[:42]}, timeout=2)
    except requests.RequestException:
        pass

def do_device(cmd, ok_msg):
    rep = send_esp(cmd)
    if rep == "ERROR" and resolve_esp():          # mat ket noi thi tim lai ESP32
        rep = send_esp(cmd)
    print("ESP32:", rep)
    if rep.startswith("OK"):
        speak(ok_msg)
    else:
        speak("Em không kết nối được với mạch, anh kiểm tra lại giúp em nhé")

# ---------------- WIFI ----------------
def run_netsh(*args):
    out = subprocess.run(["netsh", "wlan", *args], capture_output=True)
    return out.stdout.decode("utf-8", errors="ignore")

def wifi_profiles():
    names = []
    for line in run_netsh("show", "profiles").splitlines():
        if line.startswith("    ") and ":" in line:
            name = line.split(":", 1)[1].strip()
            if name:
                names.append(name)
    return names

def wifi_current():
    for line in run_netsh("show", "interfaces").splitlines():
        s = line.strip()
        if s.startswith("SSID") and ":" in s:
            return s.split(":", 1)[1].strip()
    return None

def match_network(spoken):
    s = unidecode(spoken).lower()
    for n in NETWORKS:                             # khop theo tu khoa trong ten mang
        nn = unidecode(n).lower().replace(" ", "")
        for tok in re.findall(r"[a-z0-9]+", s):
            if len(tok) >= 4 and tok in nn:
                return n
    norm = {unidecode(n).lower(): n for n in NETWORKS}
    m = difflib.get_close_matches(s, norm.keys(), n=1, cutoff=0.3)
    return norm[m[0]] if m else None

def switch_network(spoken):
    name = match_network(spoken)
    if not name:
        speak("Em không thấy mạng đó trong danh sách")
        return
    if wifi_current() == name:
        speak(f"Đang ở mạng {name} rồi anh")
        return

    try:
        rep = requests.get(f"http://{ESP_IP}/wifi", params={"ssid": name}, timeout=3).text
    except requests.RequestException:
        rep = ""
    if rep.startswith("OK"):
        speak(f"Em chuyển cả máy và mạch sang {name}, anh đợi em chút")
    else:
        speak(f"Mạch không nhận lệnh, em chỉ chuyển máy tính sang {name}")

    run_netsh("connect", f"name={name}")
    for _ in range(15):                            # cho toi da khoang 30 giay
        pygame.time.wait(2000)
        if wifi_current() == name and resolve_esp() and send_esp("PING").startswith("OK"):
            speak(f"Xong, cả máy và mạch đã ở mạng {name}")
            return
    if wifi_current() == name:
        speak(f"Máy đã sang {name} nhưng em chưa tìm thấy mạch")
    else:
        speak("Em chưa chuyển được mạng, anh thử lại nhé")

# ---------------- TRINH DUYET / NHAC ----------------
def close_youtube():
    global yt_proc
    if yt_proc and yt_proc.poll() is None:
        subprocess.run(["taskkill", "/PID", str(yt_proc.pid), "/T", "/F"], capture_output=True)
        yt_proc = None
        return True
    yt_proc = None
    return False

def open_url(url):
    global yt_proc
    close_youtube()
    for p in EDGE_PATHS:
        if os.path.exists(p):
            yt_proc = subprocess.Popen([
                p, f"--user-data-dir={PROFILE_DIR}", "--new-window",
                "--autoplay-policy=no-user-gesture-required", url])
            return
    webbrowser.open(url)

def media_play_pause():
    VK_MEDIA_PLAY_PAUSE = 0xB3
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 2, 0)

# ---------------- YOUTUBE (loc quang cao) ----------------
SKIP_KEYS = {"adSlotRenderer", "promotedVideoRenderer", "promotedSparklesWebRenderer",
             "searchPyvRenderer", "reelShelfRenderer", "reelItemRenderer", "shortsLockupViewModel"}

def find_videos(obj):
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in SKIP_KEYS:
                continue
            if key == "videoRenderer" and isinstance(val, dict) and val.get("videoId"):
                title = "".join(r.get("text", "") for r in val.get("title", {}).get("runs", []))
                yield val["videoId"], title
            else:
                yield from find_videos(val)
    elif isinstance(obj, list):
        for item in obj:
            yield from find_videos(item)

def youtube_first(query):
    try:
        html = requests.get(
            "https://www.youtube.com/results",
            params={"search_query": query},
            headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "vi-VN,vi;q=0.9"},
            timeout=6,
        ).text
        m = re.search(r"var ytInitialData\s*=\s*({.*?});</script>", html, re.DOTALL)
        if m:
            for vid, title in find_videos(json.loads(m.group(1))):
                return vid, title
        ids = re.findall(r"watch\?v=([\w-]{11})", html)
        return (ids[0], query) if ids else (None, None)
    except (requests.RequestException, json.JSONDecodeError):
        return None, None

def play_youtube(query):
    vid, title = youtube_first(query)
    if not vid:
        speak("Em không tìm được bài đó")
        return
    print("Video:", title, f"(https://youtu.be/{vid})")
    speak(f"Em phát {query} cho anh nhé")
    show_esp(title or query)
    open_url(f"https://www.youtube.com/watch?v={vid}&autoplay=1")

# ---------------- XU LY LENH ----------------
def handle(text):
    t = text.lower()

    if "wifi" in t or "wi-fi" in t or "mạng" in t:
        if "kết nối" in t or "đổi" in t or "chuyển" in t:
            name = re.split(r"wifi|wi-fi|mạng", t, maxsplit=1)[-1].strip()
            if name:
                switch_network(name)
            else:
                speak("Anh muốn kết nối mạng nào ạ")
        elif "danh sách" in t:
            names = wifi_profiles()[:5]
            speak("Các mạng đã lưu là: " + ", ".join(names) if names else "Chưa có mạng nào được lưu")
        else:
            cur = wifi_current()
            speak(f"Máy đang kết nối mạng {cur}" if cur else "Máy đang không kết nối WiFi")

    elif any(k in t for k in ["tắt nhạc", "dừng nhạc", "tắt youtube", "tắt video", "tắt bài"]):
        if close_youtube():
            show_esp("")
            speak("Em tắt nhạc rồi")
        else:
            speak("Đang không có bài nào phát anh ạ")

    elif "tạm dừng" in t:
        media_play_pause()
        speak("Em tạm dừng rồi")

    elif "tiếp tục" in t:
        speak("Em phát tiếp nhé")
        media_play_pause()

    elif "đèn" in t:
        if "tắt" in t:
            do_device("LIGHT_OFF", "Oke, em tắt đèn rồi")
        else:
            do_device("LIGHT_ON", "Oke, em bật đèn rồi")

    elif any(k in t for k in ["quạt", "gió", "hẹn giờ", "tăng tốc"]):
        if "tắt" in t:
            do_device("FAN_OFF", "Oke, em tắt quạt rồi")
        elif "tăng" in t or "mạnh" in t or "tốc" in t:
            do_device("FAN_SPEED", "Em tăng tốc quạt rồi")
        elif "hẹn giờ" in t:
            do_device("FAN_TIMER", "Em bấm hẹn giờ cho quạt rồi")
        elif "chế độ" in t or "mát" in t or "freezing" in t:
            do_device("FAN_MODE", "Em đổi chế độ gió rồi")
        else:
            do_device("FAN_ON", "Oke, em bật quạt rồi")

    elif any(k in t for k in ["youtube", "mở bài", "phát bài", "nghe bài", "bật bài"]):
        query = ""
        for key in ["youtube", "mở bài", "phát bài", "nghe bài", "bật bài"]:
            if key in t:
                query = t.split(key, 1)[1].strip()
                break
        if query:
            play_youtube(query)
        else:
            speak("Anh muốn nghe bài gì ạ")

    elif "tạm biệt" in t or "thoát" in t:
        close_youtube()
        speak("Tạm biệt anh")
        return False

    else:
        speak("Em chưa hiểu, anh nói lại giúp em")
    return True

# ---------------- VONG LAP CHINH ----------------
def main():
    if not resolve_esp():
        print("Chua tim thay smarthouse.local, dung IP mac dinh:", ESP_IP)
    r = sr.Recognizer()
    with sr.Microphone() as mic:
        print("Dang chinh do on...")
        r.adjust_for_ambient_noise(mic, duration=1)
        speak("Em sẵn sàng rồi, anh cần gì ạ")
        while True:
            print("Dang nghe...")
            try:
                audio = r.listen(mic, timeout=5, phrase_time_limit=6)
                text = r.recognize_google(audio, language="vi-VN")
            except (sr.WaitTimeoutError, sr.UnknownValueError):
                continue
            except sr.RequestError:
                print("Loi mang khi nhan dang giong noi")
                continue
            print("Ban:", text)
            if not handle(text):
                break

if __name__ == "__main__":
    main()