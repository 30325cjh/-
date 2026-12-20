import ctypes
import io
import secrets
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from flask import Flask, Response, jsonify, request, render_template_string
import mss
from PIL import Image
import pyautogui
from screeninfo import get_monitors

app = Flask(__name__)
PIN = f"{secrets.randbelow(1000000):06d}"
selected_monitor = 1
monitor_lock = threading.Lock()


IDD_PROCESS = None

def idd_helper_path():
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    return base / "IddSampleApp.exe"

def start_virtual_display(root, status_label, combo):
    global IDD_PROCESS
    helper = idd_helper_path()
    if not helper.exists():
        messagebox.showerror("드라이버 도구 없음",
            "IddSampleApp.exe가 없습니다. PocketDisplay-IDD-x64 빌드 파일에서 앱과 같은 폴더에 놓아 주세요.")
        return
    if IDD_PROCESS is not None and IDD_PROCESS.poll() is None:
        messagebox.showinfo("PocketDisplay", "가상 디스플레이 시작 프로그램이 이미 실행 중입니다.")
        return
    try:
        IDD_PROCESS = subprocess.Popen(
            [str(helper), "--background"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        status_label.config(text="가상 디스플레이 등록 대기 중")
        root.after(3000, lambda: refresh_monitors(combo, status_label))
    except OSError as exc:
        messagebox.showerror("실행 실패", str(exc))

def refresh_monitors(combo, status_label):
    global selected_monitor
    try:
        monitors = get_monitors()
        labels = [f"디스플레이 {i + 1} — {m.width} × {m.height}" for i, m in enumerate(monitors)]
        if not labels:
            labels = ["기본 디스플레이"]
        combo.configure(values=labels)
        combo.current(len(labels) - 1 if len(labels) > 1 else 0)
        selected_monitor = combo.current() + 1
        status_label.config(text=f"디스플레이 {len(labels)}개 감지됨")
    except Exception as exc:
        status_label.config(text=f"디스플레이 조회 실패: {exc}")

def stop_virtual_display():
    global IDD_PROCESS
    helper = idd_helper_path()
    try:
        if helper.exists():
            subprocess.run([str(helper), "--stop"], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        elif IDD_PROCESS is not None and IDD_PROCESS.poll() is None:
            IDD_PROCESS.terminate()
    except Exception:
        if IDD_PROCESS is not None and IDD_PROCESS.poll() is None:
            IDD_PROCESS.terminate()
    IDD_PROCESS = None

PAGE = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>PocketDisplay</title>
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
html,body{margin:0;width:100%;height:100%;background:#080b10;color:#f4f6fa;font-family:system-ui,-apple-system,sans-serif}
body{min-height:100dvh;display:flex;flex-direction:column;overflow:hidden}
header{height:44px;flex:none;padding:0 14px;display:flex;align-items:center;justify-content:space-between;background:#171d27}
h1{font-size:16px;margin:0}.status{font-size:12px;color:#8fe0ad}
main{flex:1;min-height:0;display:flex;flex-direction:column;gap:8px;padding:8px;max-width:1500px;width:100%;margin:auto}
#screenWrap{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;background:#000;border:1px solid #303948;border-radius:10px;overflow:hidden}
#screen{display:block;width:100%;height:100%;object-fit:contain}
#keyboard{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;flex:none}
button{min-height:40px;border:1px solid #3b4657;border-radius:9px;background:#222c3a;color:#fff;font-size:13px;padding:7px 4px}
button:active{background:#405a7c}
#entry{display:flex;gap:6px;flex:none;padding-bottom:env(safe-area-inset-bottom)}
#text{min-width:0;flex:1;border:1px solid #3b4657;border-radius:9px;background:#151b24;color:white;padding:10px;font-size:16px}
#send{min-width:64px}
.note{font-size:11px;color:#9aa7b8;margin:0;line-height:1.35}
@media (orientation:landscape){
 header{height:36px}
 main{padding:5px;gap:5px}
 #keyboard{grid-template-columns:repeat(8,minmax(0,1fr))}
 button{min-height:34px;font-size:12px}
 #entry{padding-bottom:2px}
 .note{display:none}
}
@media (orientation:portrait){
 #screenWrap{flex:1}
 #keyboard{grid-template-columns:repeat(4,minmax(0,1fr))}
}
</style>
</head>
<body>
<header><h1>PocketDisplay</h1><span class="status" id="status">연결됨</span></header>
<main>
<div id="screenWrap"><img id="screen" alt="노트북 보조 디스플레이"></div>
<div id="keyboard">
<button data-key="ENTER">Enter</button><button data-key="ESC">Esc</button>
<button data-key="TAB">Tab</button><button data-key="BACKSPACE">Backspace</button>
<button data-key="SPACE">Space</button><button data-key="UP">↑</button>
<button data-key="DOWN">↓</button><button data-key="LEFT">←</button>
<button data-key="RIGHT">→</button><button data-key="DELETE">Del</button>
</div>
<div id="entry"><input id="text" autocomplete="off" autocapitalize="off" placeholder="키보드 입력"><button id="send">보내기</button></div>
<p class="note">화면은 보기 전용이며 마우스 조작은 지원하지 않습니다. 키보드 입력은 선택된 보조 디스플레이의 활성 창에 전달됩니다.</p>
</main>
<script>
const pin=prompt("노트북 화면에 표시된 6자리 PIN을 입력하세요")||"";
const img=document.getElementById("screen");
img.src="/stream?pin="+encodeURIComponent(pin);
async function send(path,data={}){
 try{
  const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Pocket-PIN":pin},body:JSON.stringify(data)});
  if(!r.ok) throw new Error("연결 오류");
 }catch(e){document.getElementById("status").textContent="연결 확인 필요";}
}
document.querySelectorAll("[data-key]").forEach(b=>b.addEventListener("click",()=>send("/input/key",{key:b.dataset.key})));
function sendText(){
 const el=document.getElementById("text"), value=el.value;
 if(value){send("/input/text",{text:value});el.value="";}
}
document.getElementById("send").addEventListener("click",sendText);
document.getElementById("text").addEventListener("keydown",e=>{
 if(e.key==="Enter"){e.preventDefault();sendText();}
});
</script>
</body></html>"""

def auth():
    supplied = request.headers.get("X-Pocket-PIN") or request.args.get("pin")
    return supplied == PIN

@app.before_request
def protect():
    if request.endpoint in ("home", "static"):
        return None
    if not auth():
        return jsonify({"error": "PIN required"}), 401

@app.route("/")
def home():
    return render_template_string(PAGE)

@app.route("/stream")
def stream():
    def frames():
        with mss.mss() as sct:
            while True:
                with monitor_lock:
                    idx = selected_monitor
                monitors = sct.monitors
                if idx >= len(monitors):
                    idx = 1
                shot = sct.grab(monitors[idx])
                frame = Image.frombytes("RGB", shot.size, shot.rgb)
                frame.thumbnail((1920, 1200))
                out = io.BytesIO()
                frame.save(out, format="JPEG", quality=72, optimize=True)
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + out.getvalue() + b"\r\n"
                time.sleep(0.10)
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/input/key", methods=["POST"])
def input_key():
    data = request.get_json(silent=True) or {}
    keys = {
        "ENTER": "enter", "ESC": "esc", "TAB": "tab",
        "BACKSPACE": "backspace", "SPACE": "space",
        "UP": "up", "DOWN": "down", "LEFT": "left",
        "RIGHT": "right", "DELETE": "delete"
    }
    key = data.get("key")
    if key not in keys:
        return jsonify(ok=False), 400
    pyautogui.press(keys[key])
    return jsonify(ok=True)

@app.route("/input/text", methods=["POST"])

def send_unicode_text(value):
    # Send UTF-16 code units so Korean and other non-ASCII text work too.
    for code_unit in (int.from_bytes(value.encode("utf-16-le")[i:i + 2], "little")
                      for i in range(0, len(value.encode("utf-16-le")), 2)):
        ctypes.windll.user32.keybd_event(0, code_unit, 0x0004, 0)
        ctypes.windll.user32.keybd_event(0, code_unit, 0x0004 | 0x0002, 0)


def input_text():
    data = request.get_json(silent=True) or {}
    value = str(data.get("text", ""))[:500]
    send_unicode_text(value)
    return jsonify(ok=True)

def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()

def start_server():
    app.run(host="0.0.0.0", port=8765, threaded=True, use_reloader=False)

def main():
    global selected_monitor
    root = tk.Tk()
    root.title("PocketDisplay")
    root.geometry("520x390")
    root.resizable(False, False)
    tk.Label(root, text="PocketDisplay", font=("Segoe UI", 19, "bold")).pack(pady=(16, 5))
    tk.Label(root, text="아이폰과 노트북을 같은 Wi-Fi에 연결하세요.").pack()
    tk.Label(root, text=f"http://{local_ip()}:8765/", font=("Segoe UI", 12), fg="#1769aa").pack(pady=7)
    tk.Label(root, text=f"연결 PIN: {PIN}", font=("Segoe UI", 17, "bold")).pack(pady=4)

    tk.Label(root, text="아이폰으로 보낼 디스플레이").pack(pady=(10, 3))
    combo = ttk.Combobox(root, state="readonly", width=48)
    combo.pack()
    status_label = tk.Label(root, text="디스플레이 목록 확인 중", fg="#555")
    status_label.pack(pady=5)

    def changed(_=None):
        global selected_monitor
        if combo.current() >= 0:
            selected_monitor = combo.current() + 1
    combo.bind("<<ComboboxSelected>>", changed)

    controls = tk.Frame(root)
    controls.pack(pady=7)
    tk.Button(controls, text="가상 디스플레이 시작",
              command=lambda: start_virtual_display(root, status_label, combo)).pack(side="left", padx=4)
    tk.Button(controls, text="목록 새로고침",
              command=lambda: refresh_monitors(combo, status_label)).pack(side="left", padx=4)
    tk.Button(controls, text="가상 디스플레이 종료",
              command=lambda: (stop_virtual_display(), status_label.config(text="가상 디스플레이 종료 요청됨"))).pack(side="left", padx=4)

    tk.Label(root, text="가상 디스플레이 드라이버는 별도 설치 및 Windows의 드라이버 서명 정책을 통과해야 합니다.",
             wraplength=470, justify="center", fg="#777").pack(pady=8)
    tk.Button(root, text="서버 및 앱 종료",
              command=lambda: (stop_virtual_display(), root.destroy())).pack()
    refresh_monitors(combo, status_label)
    threading.Thread(target=start_server, daemon=True).start()
    root.protocol("WM_DELETE_WINDOW", lambda: (stop_virtual_display(), root.destroy()))
    root.mainloop()

if __name__ == "__main__":
    main()
