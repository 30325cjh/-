import ctypes
import io
import secrets
import socket
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from flask import Flask, Response, jsonify, request, render_template_string
import mss
from PIL import Image
import pyautogui
from screeninfo import get_monitors

app = Flask(__name__)
PIN = f"{secrets.randbelow(1000000):06d}"
selected_monitor = 1
monitor_lock = threading.Lock()
mode_lock = threading.Lock()
touchpad_mode = False
stop_event = threading.Event()
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
WM_SYSCOMMAND = 0x0112
SC_MONITORPOWER = 0xF170

PAGE = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>PocketDisplay</title>
<style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;background:#080b10;color:#f4f6fa;font-family:system-ui,-apple-system,sans-serif;overflow:hidden}
body{display:flex;flex-direction:column}header{height:48px;flex:none;padding:0 12px;display:flex;align-items:center;justify-content:space-between;background:#171d27;gap:8px}
h1{font-size:16px;margin:0}.status{font-size:11px;color:#9adcb0}
button{border:1px solid #45546a;border-radius:10px;background:#263448;color:#fff;font-size:13px;padding:9px 12px;min-height:38px}
button:active{background:#49688e}main{flex:1;min-height:0;display:flex;flex-direction:column;gap:8px;padding:8px}
#screenWrap{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;background:#000;border:1px solid #303948;border-radius:10px;overflow:hidden}
#screen{display:block;width:100%;height:100%;object-fit:contain}
#keyboard{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;flex:none}
#entry{display:flex;gap:6px;flex:none;padding-bottom:env(safe-area-inset-bottom)}
#text{min-width:0;flex:1;border:1px solid #3b4657;border-radius:9px;background:#151b24;color:white;padding:10px;font-size:16px}
#pad{display:none;flex:1;min-height:0;border:1px solid #35445a;border-radius:16px;background:radial-gradient(ellipse at center,#182331,#0a0e14 75%);touch-action:none;user-select:none;align-items:center;justify-content:center;color:#8796aa;font-size:14px}
#pad.active{display:flex}#screenWrap.hidden,#keyboard.hidden,#entry.hidden{display:none}
#padHint{pointer-events:none;text-align:center;line-height:1.8}
.note{font-size:11px;color:#9aa7b8;margin:0}
@media(orientation:landscape){header{height:40px}main{padding:5px;gap:5px}#keyboard{grid-template-columns:repeat(8,minmax(0,1fr))}button{min-height:32px;padding:5px;font-size:12px}.note{display:none}}
</style></head><body>
<header><h1>PocketDisplay</h1><span class="status" id="status">연결됨</span><button id="modeBtn">터치패드 모드</button></header>
<main>
<div id="screenWrap"><img id="screen" alt="노트북 화면"></div>
<div id="pad"><div id="padHint">터치패드<br>한 손가락 이동 · 탭 클릭<br>두 손가락 스크롤 · 두 손가락 탭 우클릭</div></div>
<div id="keyboard"><button data-key="ENTER">Enter</button><button data-key="ESC">Esc</button><button data-key="TAB">Tab</button><button data-key="BACKSPACE">Backspace</button><button data-key="SPACE">Space</button><button data-key="UP">↑</button><button data-key="DOWN">↓</button><button data-key="LEFT">←</button><button data-key="RIGHT">→</button><button data-key="DELETE">Del</button></div>
<div id="entry"><input id="text" autocomplete="off" autocapitalize="off" placeholder="키보드 입력"><button id="send">보내기</button></div>
<p class="note">기본 모드에서는 노트북 모니터 전원을 끄고 화면을 전송합니다. 그래픽 장치에 따라 모니터가 꺼진 동안 캡처가 검게 나올 수 있습니다.</p>
</main>
<script>
const pin=prompt("노트북 화면에 표시된 6자리 PIN을 입력하세요")||"";
const img=document.getElementById("screen"),pad=document.getElementById("pad"),btn=document.getElementById("modeBtn"),statusEl=document.getElementById("status");
img.src="/stream?pin="+encodeURIComponent(pin);
let mode=false;
async function send(path,data={}){const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Pocket-PIN":pin},body:JSON.stringify(data)});if(!r.ok)throw Error("요청 실패");return r.json()}
function showMode(v){mode=v;document.getElementById("screenWrap").classList.toggle("hidden",v);pad.classList.toggle("active",v);document.getElementById("keyboard").classList.toggle("hidden",v);document.getElementById("entry").classList.toggle("hidden",v);btn.textContent=v?"화면 공유 모드":"터치패드 모드";statusEl.textContent=v?"터치패드 사용 중":"화면 공유 중"}
btn.onclick=async()=>{try{const x=await send("/mode",{touchpad:!mode});showMode(x.touchpad)}catch(e){statusEl.textContent="연결 오류"}};
document.querySelectorAll("[data-key]").forEach(b=>b.onclick=()=>send("/input/key",{key:b.dataset.key}).catch(()=>{}));
function sendText(){const el=document.getElementById("text"),v=el.value;if(v){send("/input/text",{text:v}).catch(()=>{});el.value=""}}
document.getElementById("send").onclick=sendText;document.getElementById("text").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();sendText()}};
const points=new Map();let lastMid=null,gestureMoved=false,tapTimer=0;
function postMove(dx,dy){if(Math.abs(dx)+Math.abs(dy)>0)send("/input/move",{dx:Math.round(dx),dy:Math.round(dy)}).catch(()=>{})}
function postScroll(dy){if(dy)send("/input/scroll",{dy:Math.round(dy)}).catch(()=>{})}
pad.addEventListener("pointerdown",e=>{e.preventDefault();pad.setPointerCapture(e.pointerId);points.set(e.pointerId,{x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY});gestureMoved=false;if(points.size===2){const a=[...points.values()];lastMid=(a[0].y+a[1].y)/2}});
pad.addEventListener("pointermove",e=>{if(!points.has(e.pointerId))return;e.preventDefault();const p=points.get(e.pointerId),dx=e.clientX-p.x,dy=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;if(Math.abs(dx)+Math.abs(dy)>2)gestureMoved=true;
 if(points.size===1)postMove(dx*1.55,dy*1.55);
 else if(points.size>=2){const a=[...points.values()],mid=(a[0].y+a[1].y)/2;if(lastMid!==null)postScroll((lastMid-mid)*1.5);lastMid=mid}});
function endPointer(e){const p=points.get(e.pointerId);if(p&&!gestureMoved&&Math.hypot(e.clientX-p.startX,e.clientY-p.startY)<12){if(points.size===1)send("/input/click",{button:"left"}).catch(()=>{});else send("/input/click",{button:"right"}).catch(()=>{})}points.delete(e.pointerId);lastMid=null;gestureMoved=false}
pad.addEventListener("pointerup",endPointer);pad.addEventListener("pointercancel",e=>{points.delete(e.pointerId);lastMid=null});
</script></body></html>"""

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

def keep_awake():
    if hasattr(ctypes, "windll"):
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)

def set_monitor_power(on):
    if not hasattr(ctypes, "windll"):
        return False
    # Windows monitor power request: -1 = on, 2 = off.
    ctypes.windll.user32.SendMessageW(0xFFFF, WM_SYSCOMMAND, SC_MONITORPOWER, -1 if on else 2)
    return True

@app.route("/mode", methods=["POST"])
def set_mode():
    global touchpad_mode
    data = request.get_json(silent=True) or {}
    value = bool(data.get("touchpad", False))
    with mode_lock:
        touchpad_mode = value
    keep_awake()
    set_monitor_power(value)
    return jsonify(ok=True, touchpad=value)

@app.route("/stream")
def stream():
    def frames():
        with mss.mss() as sct:
            while not stop_event.is_set():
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
                # 첫 프레임을 iPhone에 전달한 뒤에만 모니터를 끈다.
                if not getattr(frames, "_initial_frame_sent", False):
                    frames._initial_frame_sent = True
                    time.sleep(1.5)
                    with mode_lock:
                        should_power_off = not touchpad_mode
                    if should_power_off:
                        set_monitor_power(False)
                time.sleep(0.10)
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/input/key", methods=["POST"])
def input_key():
    data = request.get_json(silent=True) or {}
    keys = {"ENTER":"enter","ESC":"esc","TAB":"tab","BACKSPACE":"backspace","SPACE":"space",
            "UP":"up","DOWN":"down","LEFT":"left","RIGHT":"right","DELETE":"delete"}
    key = data.get("key")
    if key not in keys:
        return jsonify(ok=False), 400
    pyautogui.press(keys[key])
    return jsonify(ok=True)

@app.route("/input/text", methods=["POST"])
def input_text():
    value = str((request.get_json(silent=True) or {}).get("text", ""))[:500]
    encoded = value.encode("utf-16-le")
    for i in range(0, len(encoded), 2):
        unit = int.from_bytes(encoded[i:i+2], "little")
        ctypes.windll.user32.keybd_event(0, unit, 0x0004, 0)
        ctypes.windll.user32.keybd_event(0, unit, 0x0006, 0)
    return jsonify(ok=True)

@app.route("/input/move", methods=["POST"])
def input_move():
    d = request.get_json(silent=True) or {}
    dx = max(-300, min(300, int(d.get("dx", 0))))
    dy = max(-300, min(300, int(d.get("dy", 0))))
    pyautogui.moveRel(dx, dy, duration=0)
    return jsonify(ok=True)

@app.route("/input/click", methods=["POST"])
def input_click():
    button = (request.get_json(silent=True) or {}).get("button", "left")
    if button not in ("left", "right"):
        return jsonify(ok=False), 400
    pyautogui.click(button=button)
    return jsonify(ok=True)

@app.route("/input/scroll", methods=["POST"])
def input_scroll():
    dy = max(-120, min(120, int((request.get_json(silent=True) or {}).get("dy", 0))))
    pyautogui.scroll(int(dy / 12))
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

def refresh_monitors(combo, status_label):
    global selected_monitor
    try:
        monitors = get_monitors()
        labels = [f"디스플레이 {i + 1} — {m.width} × {m.height}" for i, m in enumerate(monitors)]
        combo.configure(values=labels)
        combo.current(0)
        selected_monitor = 1
        status_label.config(text=f"디스플레이 {len(labels)}개 감지됨")
    except Exception as exc:
        status_label.config(text=f"디스플레이 조회 실패: {exc}")

def main():
    global selected_monitor
    root = tk.Tk()
    root.title("PocketDisplay")
    root.geometry("510x340")
    root.resizable(False, False)
    tk.Label(root, text="PocketDisplay", font=("Segoe UI", 20, "bold")).pack(pady=(16, 5))
    tk.Label(root, text="아이폰과 노트북을 같은 Wi-Fi에 연결하세요.").pack()
    tk.Label(root, text=f"http://{local_ip()}:8765/", font=("Segoe UI", 12), fg="#1769aa").pack(pady=7)
    tk.Label(root, text=f"연결 PIN: {PIN}", font=("Segoe UI", 17, "bold")).pack(pady=4)
    tk.Label(root, text="전송할 노트북 디스플레이").pack(pady=(10, 3))
    combo = ttk.Combobox(root, state="readonly", width=48)
    combo.pack()
    status_label = tk.Label(root, text="디스플레이 목록 확인 중", fg="#555")
    status_label.pack(pady=5)
    def changed(_=None):
        global selected_monitor
        if combo.current() >= 0:
            selected_monitor = combo.current() + 1
    combo.bind("<<ComboboxSelected>>", changed)
    tk.Button(root, text="디스플레이 목록 새로고침", command=lambda: refresh_monitors(combo, status_label)).pack(pady=5)
    tk.Label(root, text="기본 모드: 모니터 전원 끔 · 터치패드 모드: 모니터 전원 켬",
             wraplength=470, justify="center", fg="#555").pack(pady=5)
    def close():
        stop_event.set()
        set_monitor_power(True)
        root.destroy()
    tk.Button(root, text="서버 및 앱 종료", command=close).pack(pady=7)
    refresh_monitors(combo, status_label)
    keep_awake()
    # 앱 시작 직후에는 화면을 끄지 않는다. iPhone이 PIN 인증 후 첫 프레임을 받은 뒤 끈다.
    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=8765, threaded=True, use_reloader=False), daemon=True).start()
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()

if __name__ == "__main__":
    main()
