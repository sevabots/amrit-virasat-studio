# -*- coding: utf-8 -*-
"""
midi_knobs.py — Live MIDI CC rotary-knob bridge + zero-install Phone/iPad Wi-Fi Knob Console (2026-12-13)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Connects ANY hardware USB MIDI knob controller (Korg nanoKONTROL2, Akai LPD8/MIDI Mix, Behringer X-Touch,
M-VAVE SMC-Mixer) OR virtual MIDI (macOS IAC Driver + Open Stage Control) OR a built-in Wi-Fi HTML5 touch
rotary-knob console straight to Amrit Virasat Studio's StudioKnob widgets.
"""
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Signal

try:
    import rtmidi
    RTMIDI_OK = True
except Exception:
    RTMIDI_OK = False


def list_midi_inputs():
    if not RTMIDI_OK:
        return []
    try:
        mi = rtmidi.MidiIn()
        ports = list(mi.get_ports())
        mi.delete()
        return ports
    except Exception:
        return []


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class MidiKnobBridge(QObject):
    """Thread-safe MIDI CC + Wi-Fi touch knob bridge to StudioKnob widgets."""
    cc_received = Signal(int, int)       # (cc_num, value 0..127)
    preset_received = Signal(str)        # preset name from Wi-Fi console
    status_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mi = None
        self._port_name = None
        self._knobs = {}                 # cc_num -> StudioKnob
        self._learning_knob = None
        self._web_server = None
        self._web_url = None
        self.cc_received.connect(self._dispatch_cc)

    def bind(self, cc_num: int, knob):
        self._knobs[int(cc_num)] = knob
        knob.set_midi_cc(int(cc_num))

    def start_learn(self, knob):
        if self._learning_knob and self._learning_knob is not knob:
            self._learning_knob.set_learning(False)
        self._learning_knob = knob
        knob.set_learning(True)
        self.status_changed.emit(f"🎹 MIDI Learn: twist any knob for '{knob._label}'…")

    def _dispatch_cc(self, cc: int, val: int):
        if self._learning_knob is not None:
            k = self._learning_knob
            self._learning_knob = None
            for old_cc in [c for c, obj in self._knobs.items() if obj is k]:
                del self._knobs[old_cc]
            self.bind(cc, k)
            k.set_from_midi(val)
            self.status_changed.emit(f"🎹 Bound CC{cc} → {k._label}")
            return
        knob = self._knobs.get(cc)
        if knob is not None and knob.isEnabled():
            knob.set_from_midi(val)

    def open_midi(self, port_index=0):
        self.close_midi()
        if not RTMIDI_OK:
            return False, "python-rtmidi not installed"
        mi = rtmidi.MidiIn()
        ports = mi.get_ports()
        if not ports:
            mi.delete()
            return False, "No MIDI device found (connect USB MIDI or enable macOS IAC Driver)"
        idx = max(0, min(int(port_index), len(ports) - 1))
        mi.open_port(idx)

        def _cb(event, _data=None):
            msg, _dt = event
            if len(msg) >= 3 and (msg[0] & 0xF0) == 0xB0:
                self.cc_received.emit(int(msg[1]), int(msg[2]))

        mi.set_callback(_cb)
        self._mi = mi
        self._port_name = ports[idx]
        self.status_changed.emit(f"🎹 MIDI connected: {self._port_name}")
        return True, self._port_name

    def close_midi(self):
        if self._mi is not None:
            try:
                self._mi.close_port()
                self._mi.delete()
            except Exception:
                pass
            self._mi = None
            self._port_name = None

    # ── Zero-install Phone / iPad Wi-Fi Rotary Knob Console ──
    def start_phone_console(self, port=8765):
        if self._web_server is not None:
            return self._web_url
        bridge = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def do_GET(self):
                u = urlparse(self.path)
                if u.path == "/cc":
                    q = parse_qs(u.query)
                    cc = int(q.get("cc", ["1"])[0])
                    val = int(q.get("v", ["0"])[0])
                    bridge.cc_received.emit(cc, max(0, min(127, val)))
                    self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
                    return
                if u.path == "/preset":
                    q = parse_qs(u.query)
                    name = q.get("name", ["katha"])[0]
                    bridge.preset_received.emit(name)
                    self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
                    return
                if u.path == "/state":
                    data = {cc: {"label": k._label, "val": round(k.value(), 2), "min": k._min,
                                 "max": k._max, "unit": k._unit,
                                 "cc_val": int(round(k._frac() * 127))}
                            for cc, k in sorted(bridge._knobs.items())}
                    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers(); self.wfile.write(raw)
                    return
                html = _PHONE_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers(); self.wfile.write(html)

        srv = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        self._web_server = srv
        self._web_url = f"http://{local_ip()}:{port}"
        self.status_changed.emit(f"📱 Phone Knobs live: {self._web_url}")
        return self._web_url

    def stop_phone_console(self):
        if self._web_server is not None:
            try:
                self._web_server.shutdown()
                self._web_server.server_close()
            except Exception:
                pass
            self._web_server = None
            self._web_url = None


_PHONE_HTML = """<!doctype html>
<html lang="pa"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>Amrit Virasat · Studio Knobs</title>
<style>
body{margin:0;background:#0b0e1a;color:#eef2ff;font-family:-apple-system,system-ui,sans-serif;padding:14px;touch-action:none}
h2{margin:0 0 12px;color:#F4A848;font-size:18px;text-align:center}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;max-width:460px;margin:0 auto}
.card{background:#14192d;border:1px solid #2b3356;border-radius:14px;padding:10px 6px;text-align:center;user-select:none}
.lbl{font-size:12px;color:#c2c9e6;margin-bottom:6px;font-weight:600}
svg{width:88px;height:88px;display:block;margin:0 auto;cursor:grab}
.val{font-family:ui-monospace,monospace;font-size:13px;font-weight:700;margin-top:4px;color:#fff}
.presets{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;max-width:460px;margin:16px auto 0}
button{background:#1d2440;color:#eef2ff;border:1px solid #3d4a72;border-radius:10px;padding:11px;font-size:13px;font-weight:600}
button.pri{background:#e23a62;border-color:#e23a62}
</style></head><body>
<h2>🎛 Amrit Virasat · Rotary Knobs</h2>
<div class="grid" id="grid"></div>
<div class="presets">
  <button class="pri" onclick="pre('katha')">🏛 Katha / Darbar</button>
  <button onclick="pre('pure')">🎵 Pure Vocal</button>
  <button onclick="pre('tape')">📻 78rpm / Tape</button>
  <button onclick="pre('room')">🎙 Phone / Room</button>
</div>
<script>
const KNOBS=[
  {cc:1,label:'Noise AI',min:0,max:100,v:100,u:'%',col:'#00e5a0'},
  {cc:2,label:'Echo/Reverb',min:0,max:30,v:17,u:'%',col:'#b88cff'},
  {cc:3,label:'Hall Size',min:0.5,max:2.2,v:1.15,u:'s',col:'#4fc3f7'},
  {cc:4,label:'Warmth',min:-6,max:6,v:0,u:'dB',col:'#F4A848'},
  {cc:5,label:'Presence',min:-4,max:6,v:1.5,u:'dB',col:'#ff8a65'},
  {cc:6,label:'Voice Gain',min:-12,max:12,v:0,u:'dB',col:'#e23a62'},
];
function arcPath(cx,cy,r,a0,a1){
  const rad=d=>d*Math.PI/180,x0=cx+r*Math.cos(rad(a0)),y0=cy+r*Math.sin(rad(a0));
  const x1=cx+r*Math.cos(rad(a1)),y1=cy+r*Math.sin(rad(a1));
  const lg=(a1-a0)>180?1:0;
  return `M ${x0} ${y0} A ${r} ${r} 0 ${lg} 1 ${x1} ${y1}`;
}
function draw(k,el){
  const f=(k.v-k.min)/(k.max-k.min),ang=135+270*f,rad=ang*Math.PI/180;
  const x2=44+22*Math.cos(rad),y2=44+22*Math.sin(rad);
  el.querySelector('.fg').setAttribute('d',f>0.005?arcPath(44,44,34,135,ang):'');
  el.querySelector('.nd').setAttribute('x2',x2);el.querySelector('.nd').setAttribute('y2',y2);
  el.querySelector('.val').textContent=(k.max-k.min<20?k.v.toFixed(1):Math.round(k.v))+k.u;
}
function send(k){
  const ccVal=Math.round(((k.v-k.min)/(k.max-k.min))*127);
  fetch(`/cc?cc=${k.cc}&v=${ccVal}`).catch(()=>{});
}
function pre(n){fetch('/preset?name='+n).then(()=>setTimeout(sync,150));}
const g=document.getElementById('grid');
KNOBS.forEach(k=>{
  const c=document.createElement('div');c.className='card';
  c.innerHTML=`<div class="lbl">${k.label}</div>
    <svg viewBox="0 0 88 88">
      <path d="${arcPath(44,44,34,135,405)}" fill="none" stroke="#232842" stroke-width="6" stroke-linecap="round"/>
      <path class="fg" fill="none" stroke="${k.col}" stroke-width="6" stroke-linecap="round"/>
      <circle cx="44" cy="44" r="26" fill="#1b2038" stroke="#3c4466" stroke-width="1.5"/>
      <line class="nd" x1="44" y1="44" x2="44" y2="22" stroke="${k.col}" stroke-width="3" stroke-linecap="round"/>
    </svg><div class="val"></div>`;
  let sy=null,sv=null;
  const start=y=>{sy=y;sv=k.v;};
  const move=y=>{if(sy===null)return;const d=(sy-y)/140;k.v=Math.max(k.min,Math.min(k.max,sv+d*(k.max-k.min)));draw(k,c);send(k);};
  const end=()=>{sy=null;};
  c.addEventListener('pointerdown',e=>{c.setPointerCapture(e.pointerId);start(e.clientY);});
  c.addEventListener('pointermove',e=>move(e.clientY));
  c.addEventListener('pointerup',end);c.addEventListener('pointercancel',end);
  draw(k,c);k._el=c;g.appendChild(c);
});
function sync(){fetch('/state').then(r=>r.json()).then(d=>{KNOBS.forEach(k=>{if(d[k.cc]){k.v=d[k.cc].val;draw(k,k._el);}});}).catch(()=>{});}
sync();
</script></body></html>
"""


def write_open_stage_control_layout(path: Path):
    """Export an official Open Stage Control (openstagecontrol.ammd.net) session JSON for iPhone/iPad."""
    widgets = []
    specs = [
        ("noise_ai", "Noise AI", 1, 0, 100, 100, "#00e5a0"),
        ("reverb", "Echo / Reverb", 2, 0, 30, 17, "#b88cff"),
        ("hall_size", "Hall Size", 3, 0.5, 2.2, 1.15, "#4fc3f7"),
        ("warmth", "Warmth dB", 4, -6, 6, 0, "#F4A848"),
        ("presence", "Presence dB", 5, -4, 6, 1.5, "#ff8a65"),
        ("voice_db", "Voice Gain", 6, -12, 12, 0, "#e23a62"),
    ]
    for i, (wid, lab, cc, mn, mx, dv, col) in enumerate(specs):
        widgets.append({
            "type": "knob", "id": wid, "label": lab,
            "left": f"{(i % 3) * 33 + 2}%", "top": f"{(i // 3) * 44 + 6}%",
            "width": "30%", "height": "38%",
            "colorFill": col, "range": {"min": mn, "max": mx}, "default": dv,
            "address": "/control", "preArgs": [1, cc], "target": ["midi:IAC Driver Bus 1"],
        })
    session = {
        "createdWith": "Amrit Virasat Studio",
        "type": "session", "version": "1.31.0",
        "content": {"type": "root", "id": "root", "label": "Amrit Virasat Studio Knobs", "widgets": widgets},
    }
    path.write_text(json.dumps(session, indent=2), encoding="utf-8")
    return path
