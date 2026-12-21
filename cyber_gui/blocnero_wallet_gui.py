import http.server
import json
import os
import subprocess
import threading
import time
import urllib.request
from collections import deque

BCN_DIR = r"E:\blocuniverse\bcn_data"
EXE_PATH = r"E:\blocuniverse\BLOCNERO-core\build-win64\src\BLOCNEROWallet.exe"
WALLET_FILE = os.path.join(BCN_DIR, "lillo_bcn_genesis.wallet")
PORT = 8073

LOG_RING = deque(maxlen=2000)
LOG_LOCK = threading.Lock()
PROC = None
PROC_LOCK = threading.Lock()


def append_log(line: str):
    with LOG_LOCK:
        LOG_RING.append(line.rstrip("\r\n"))


def start_wallet():
    global PROC
    with PROC_LOCK:
        if PROC is not None and PROC.poll() is None:
            return
        env = os.environ.copy()
        env["PATH"] = r"C:\mingw64\bin;C:\msys64\mingw64\bin;" + env.get("PATH", "")
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        PROC = subprocess.Popen(
            [
                EXE_PATH,
                "-w", WALLET_FILE,
                "-p", "lillot",
                "-r", "127.0.0.1:2186",
            ],
            cwd=BCN_DIR,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=flags,
        )
        append_log("[BLOCNEROWallet CYBER GUI] Started BLOCNEROWallet.exe (PID %d)" % PROC.pid)

        def reader():
            try:
                for raw in PROC.stdout:
                    append_log(raw)
            except Exception as e:
                append_log(f"[READER ERR] {e}")

        threading.Thread(target=reader, daemon=True).start()


def send_cmd(cmd: str):
    with PROC_LOCK:
        if PROC and PROC.poll() is None and PROC.stdin:
            try:
                PROC.stdin.write(cmd.strip() + "\n")
                PROC.stdin.flush()
                append_log(f"[CLI >] {cmd.strip()}")
                return True
            except Exception as e:
                append_log(f"[CLI ERR] {e}")
    return False


def query_daemon_rpc():
    try:
        with urllib.request.urlopen("http://127.0.0.1:2186/getinfo", timeout=1.5) as resp:
            j = json.loads(resp.read().decode("utf-8", errors="replace"))
            h = int(j.get("height", 0))
            return {"ok": True, "height": h, "synced": bool(j.get("synced", False))}
    except Exception:
        return {"ok": False, "height": 0, "synced": False}


HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>BLOC NERO (BCN) Wallet // CLI &amp; Neural Terminal</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Share+Tech+Mono&display=swap">
<style>
  :root { --bg:#05060a; --card:rgba(11,14,22,0.9); --accent:#f26822; --green:#22c55e; --text:#f3f4f6; --muted:#9ca3af; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:'Orbitron','Segoe UI',sans-serif; overflow:hidden; height:100vh; display:flex; flex-direction:column; }
  body::after { content:''; position:fixed; inset:0; pointer-events:none; z-index:99; background:repeating-linear-gradient(0deg, rgba(255,255,255,0.015) 0px, rgba(255,255,255,0.015) 1px, transparent 1px, transparent 3px); }
  #bg-canvas { position:fixed; inset:0; width:100vw; height:100vh; z-index:0; pointer-events:none; }
  .wrap { position:relative; z-index:2; display:flex; flex-direction:column; height:100vh; padding:14px 18px; gap:12px; }
  .topbar { display:flex; align-items:center; justify-content:space-between; background:var(--card); border:1px solid rgba(242,104,34,0.45); border-radius:12px; padding:10px 16px; }
  .brand { display:flex; align-items:center; gap:14px; }
  .brand h1 { font-size:18px; letter-spacing:1.2px; }
  .brand h1 span { color:var(--accent); }
  .pill { padding:4px 12px; border-radius:999px; font-size:12px; font-weight:700; border:1px solid rgba(34,197,94,0.5); background:rgba(34,197,94,0.14); color:var(--green); }
  .pill.off { border-color:rgba(242,104,34,0.5); background:rgba(242,104,34,0.14); color:var(--accent); }
  .grid { display:grid; grid-template-columns: 320px 1fr; gap:12px; flex:1; min-height:0; }
  .panel { background:var(--card); border:1px solid rgba(242,104,34,0.38); border-radius:12px; padding:14px; display:flex; flex-direction:column; gap:10px; min-height:0; }
  .holo-box { display:flex; flex-direction:column; align-items:center; padding:8px; background:radial-gradient(circle, rgba(242,104,34,0.16), rgba(6,7,11,0.92) 72%); border:1px solid rgba(242,104,34,0.4); border-radius:10px; }
  .stat-row { display:flex; justify-content:space-between; font-size:12.5px; padding:7px 9px; background:rgba(6,7,11,0.65); border-radius:6px; border:1px solid rgba(255,255,255,0.06); }
  .stat-row b { color:var(--accent); font-family:'Share Tech Mono',Consolas,monospace; font-size:13.5px; }
  .quick-cmds { display:flex; flex-wrap:wrap; gap:6px; }
  .log-hdr { display:flex; justify-content:space-between; align-items:center; }
  .btn { background:rgba(242,104,34,0.16); color:#fff; border:1px solid rgba(242,104,34,0.5); border-radius:6px; padding:5px 12px; font-size:12px; font-weight:600; cursor:pointer; font-family:'Orbitron','Segoe UI',sans-serif; }
  .btn:hover { background:var(--accent); }
  #logs { flex:1; min-height:0; overflow-y:auto; background:radial-gradient(circle at 50% 0%, rgba(242,104,34,0.08), #040508 70%); border:1px solid rgba(242,104,34,0.42); border-radius:8px; padding:10px 12px; font-family:'Share Tech Mono',Consolas,monospace; font-size:12.5px; line-height:1.55; color:#d1d5db; user-select:text; box-shadow:inset 0 0 28px rgba(0,0,0,0.85); }
  .log-row { padding:2px 8px; border-left:2px solid rgba(242,104,34,0.28); margin-bottom:2px; white-space:pre-wrap; word-break:break-word; }
  .log-row.ok { border-left-color:#22c55e; background:rgba(34,197,94,0.04); }
  .log-row.ai { border-left-color:#f26822; background:rgba(242,104,34,0.06); }
  .log-row.err { border-left-color:#ef4444; background:rgba(239,68,68,0.08); }
  .bn-ts { color:#64748b; margin-right:6px; }
  .bn-badge { display:inline-block; padding:0 6px; border-radius:4px; font-size:11px; font-weight:700; margin-right:6px; letter-spacing:0.5px; }
  .bn-info { color:#38bdf8; background:rgba(56,189,248,0.12); border:1px solid rgba(56,189,248,0.35); }
  .bn-ok { color:#22c55e; font-weight:700; text-shadow:0 0 8px rgba(34,197,94,0.55); }
  .bn-ai { color:#f26822; font-weight:700; text-shadow:0 0 8px rgba(242,104,34,0.7); }
  .bn-err { color:#ef4444; background:rgba(239,68,68,0.14); border:1px solid rgba(239,68,68,0.45); font-weight:700; }
  .cmd-bar { display:flex; gap:8px; }
  .cmd-bar input { flex:1; background:#06070a; border:1px solid rgba(242,104,34,0.45); border-radius:6px; padding:8px 12px; color:#fff; font-family:'Share Tech Mono',Consolas,monospace; font-size:13px; }
</style>
</head>
<body>
<canvas id="bg-canvas"></canvas>
<div class="wrap">
  <div class="topbar">
    <div class="brand">
      <canvas id="flag-canvas" width="176" height="76"></canvas>
      <div>
        <h1>BLOC<span>NERO</span> WALLET &bull; CYBER CLI TERMINAL</h1>
        <div style="font-size:11.5px;color:var(--muted);">BLOCNEROWallet.exe &bull; lillo_bcn_genesis.wallet &bull; Daemon 127.0.0.1:2186</div>
      </div>
    </div>
    <div id="rpc-pill" class="pill off">CONNECTING...</div>
  </div>
  <div class="grid">
    <div class="panel">
      <div class="holo-box">
        <canvas id="holo-canvas" width="260" height="150"></canvas>
        <div style="font-size:11px;font-weight:700;color:var(--accent);letter-spacing:1.2px;margin-top:4px;">3D HOLO-CORE &bull; WALLET AI</div>
      </div>
      <canvas id="neural-canvas" width="288" height="90" style="width:100%;height:90px;border-radius:8px;background:#06070a;border:1px solid rgba(242,104,34,0.3);"></canvas>
      <div class="stat-row"><span>Daemon Height</span><b id="st-height">--</b></div>
      <div class="stat-row"><span>Wallet Container</span><b>lillo_bcn_genesis.wallet</b></div>
      <div class="stat-row"><span>Mixin Privacy</span><b>&ge; 3 (Active)</b></div>
      <div class="quick-cmds">
        <button class="btn" onclick="sendCmd('balance')">balance</button>
        <button class="btn" onclick="sendCmd('address')">address</button>
        <button class="btn" onclick="sendCmd('neural')">neural</button>
        <button class="btn" onclick="sendCmd('status')">status</button>
        <button class="btn" onclick="sendCmd('help')">help</button>
      </div>
    </div>
    <div class="panel">
      <div class="log-hdr">
        <span style="font-size:13px;font-weight:700;color:var(--accent);">LIVE WALLET TERMINAL &amp; NEURAL STREAM</span>
        <div style="display:flex;gap:6px;">
          <button class="btn" onclick="scrollTopLogs()">Top</button>
          <button class="btn" onclick="scrollBotLogs()">Bottom</button>
        </div>
      </div>
      <div id="logs">Initializing BLOCNEROWallet...</div>
      <div class="cmd-bar">
        <input id="cmd-inp" placeholder="Type BLOCNEROWallet command (e.g. balance, address, neural, ai v6, transfer, help)..." onkeydown="if(event.key==='Enter')sendInput()" />
        <button class="btn" onclick="sendInput()">Send</button>
      </div>
    </div>
  </div>
</div>
<script>
const blocPath = new Path2D('M433,96 H567 V210 H662 L718,266 V396 L666,448 L742,524 V734 L686,790 H567 V904 H433 V790 H304 V210 H433 Z M434,324 V444 H568 L592,420 V348 L568,324 Z M434,556 V676 H590 L616,650 V582 L590,556 Z');
function buildFlagTex() {
  const w=680, h=380, c=document.createElement('canvas'); c.width=w; c.height=h;
  const g=c.getContext('2d'), bg=g.createLinearGradient(0,0,w,h);
  bg.addColorStop(0,'#131823'); bg.addColorStop(1,'#07090e'); g.fillStyle=bg; g.fillRect(0,0,w,h);
  const splitTop=w*0.45, splitBot=w*0.30, og=g.createLinearGradient(0,0,splitTop,h);
  og.addColorStop(0,'#ff8038'); og.addColorStop(0.55,'#f26822'); og.addColorStop(1,'#c43b0b'); g.fillStyle=og;
  g.beginPath(); g.moveTo(0,0); g.lineTo(splitTop,0); g.lineTo(splitBot,h); g.lineTo(0,h); g.closePath(); g.fill();
  g.strokeStyle='rgba(255,255,255,0.55)'; g.lineWidth=3; g.beginPath(); g.moveTo(splitTop,0); g.lineTo(splitBot,h); g.stroke();
  g.save(); const sc=(h*0.66)/810; g.translate(w*0.19-523*sc, h*0.5-500*sc); g.scale(sc,sc); g.fillStyle='#fff'; g.fill(blocPath,'evenodd'); g.restore();
  const leftSafe=w*0.45, maxTxtW=w*0.47; let fs=Math.round(h*0.21);
  g.save(); do { g.font='800 '+fs+'px Segoe UI,sans-serif'; if(g.measureText('BLOCNERO').width<=maxTxtW||fs<=18)break; fs-=2; } while(fs>18);
  const bw=g.measureText('BLOC').width, tw=g.measureText('BLOCNERO').width, tx=leftSafe+Math.max(0,(maxTxtW-tw)*0.45), ty=h*0.48;
  g.fillStyle='#fff'; g.fillText('BLOC',tx,ty); g.fillStyle='#f26822'; g.fillText('NERO',tx+bw,ty);
  g.font='700 '+Math.round(h*0.088)+'px Consolas,monospace'; g.fillStyle='#cbd5e1'; g.fillText('BCN // RANDOMX RX/0',tx,h*0.65); g.restore();
  return c;
}
const flagTex = buildFlagTex();
const bgC=document.getElementById('bg-canvas'), holoC=document.getElementById('holo-canvas'), neuC=document.getElementById('neural-canvas'), flagC=document.getElementById('flag-canvas');
let coins=[], W=0, H=0;
function resizeBg(){ W=bgC.width=window.innerWidth; H=bgC.height=window.innerHeight; coins=Array.from({length:22},(_,i)=>({x:Math.random()*W,y:Math.random()*H,s:0.7+Math.random(),r:10+Math.random()*8,sp:Math.random()*6.28,ssp:0.025,ember:i%2===0})); }
resizeBg(); window.addEventListener('resize',resizeBg);
function frame(ts){
  const bctx=bgC.getContext('2d'); bctx.clearRect(0,0,W,H);
  coins.forEach(c=>{ c.y+=c.s; c.sp+=c.ssp; if(c.y-c.r>H){c.y=-20;c.x=Math.random()*W;} bctx.save(); bctx.translate(c.x,c.y); bctx.scale(Math.max(0.22,Math.abs(Math.cos(c.sp))),1); bctx.globalAlpha=0.28; bctx.beginPath(); for(let k=0;k<8;k++){const a=k*Math.PI/4+Math.PI/8; k?bctx.lineTo(Math.cos(a)*c.r,Math.sin(a)*c.r):bctx.moveTo(Math.cos(a)*c.r,Math.sin(a)*c.r);} bctx.closePath(); bctx.fillStyle='#07090e'; bctx.fill(); bctx.lineWidth=1.5; bctx.strokeStyle=c.ember?'#f26822':'#fff'; bctx.stroke(); const sc=(c.r*1.25)/810; bctx.translate(-523*sc,-500*sc); bctx.scale(sc,sc); bctx.fillStyle=c.ember?'#fff':'#f26822'; bctx.fill(blocPath,'evenodd'); bctx.restore(); });
  const hctx=holoC.getContext('2d'), hw=holoC.width, hh=holoC.height, cx=hw/2, cy=hh/2, t=ts*0.0028; hctx.clearRect(0,0,hw,hh);
  const g=hctx.createRadialGradient(cx,cy,4,cx,cy,hh*0.48); g.addColorStop(0,'rgba(242,104,34,0.34)'); g.addColorStop(1,'rgba(6,7,11,0)'); hctx.fillStyle=g; hctx.fillRect(0,0,hw,hh);
  for(let r=0;r<3;r++){ hctx.save(); hctx.translate(cx,cy); hctx.rotate(t*(r%2?0.9:-0.7)+r*1.05); hctx.scale(1,0.38+0.12*Math.sin(t+r)); hctx.beginPath(); hctx.arc(0,0,hh*(0.24+r*0.08),0,Math.PI*2); hctx.strokeStyle=r===1?'rgba(255,255,255,0.65)':'rgba(242,104,34,0.85)'; hctx.lineWidth=2; hctx.stroke(); hctx.restore(); }
  hctx.save(); hctx.translate(cx,cy+Math.sin(t*1.6)*3); hctx.scale(Math.max(0.28,Math.abs(Math.cos(t*0.85))),1); const sc=(hh*0.46)/810; hctx.translate(-523*sc,-500*sc); hctx.scale(sc,sc); hctx.shadowColor='#f26822'; hctx.shadowBlur=16; hctx.fillStyle='#fff'; hctx.fill(blocPath,'evenodd'); hctx.restore();
  const nctx=neuC.getContext('2d'), nw=neuC.width, nh=neuC.height; nctx.clearRect(0,0,nw,nh);
  const layers=[6,8,6,1], xs=[26,105,185,260], pts=[]; layers.forEach((cnt,li)=>{ pts[li]=[]; for(let i=0;i<cnt;i++) pts[li].push({x:xs[li], y:12+(i+0.5)*((nh-24)/cnt)}); });
  for(let li=0;li<layers.length-1;li++) pts[li].forEach((p,pi)=>pts[li+1].forEach((q,qi)=>{ nctx.strokeStyle='rgba(242,104,34,'+(0.12+0.25*(0.5+0.5*Math.sin(t*2+pi+qi))).toFixed(2)+')'; nctx.beginPath(); nctx.moveTo(p.x,p.y); nctx.lineTo(q.x,q.y); nctx.stroke(); }));
  pts.forEach((col,li)=>col.forEach((p,pi)=>{ nctx.beginPath(); nctx.arc(p.x,p.y,li===3?4:2.5,0,Math.PI*2); nctx.fillStyle=li===3?'#22c55e':'#f26822'; nctx.fill(); }));
  const fctx=flagC.getContext('2d'), cw=flagC.width, ch=flagC.height; fctx.clearRect(0,0,cw,ch); fctx.fillStyle='#f26822'; fctx.fillRect(4,4,3,ch-8);
  const slices=32, sw=flagTex.width/slices, fW=cw-12, fH=ch-14, dw=fW/slices;
  for(let s=0;s<slices;s++){ const u=s/slices, yOff=Math.sin(u*5.8-t*1.6)*3.8*Math.pow(u,0.85); fctx.drawImage(flagTex,s*sw,0,sw+0.6,flagTex.height,7+s*dw,7+yOff,dw+0.6,fH); }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
let autoScroll=true; const logEl=document.getElementById('logs');
logEl.addEventListener('scroll',()=>{ autoScroll=(logEl.scrollHeight-logEl.scrollTop-logEl.clientHeight)<30; });
function scrollTopLogs(){ autoScroll=false; logEl.scrollTop=0; }
function scrollBotLogs(){ autoScroll=true; logEl.scrollTop=logEl.scrollHeight; }
function sendCmd(c){ fetch('/api/cmd',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cmd:c})}); }
function sendInput(){ const inp=document.getElementById('cmd-inp'); if(!inp.value.trim())return; sendCmd(inp.value); inp.value=''; }
function escHtml(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function ansiLineToHtml(raw){
  let out='', open=false; const re=/\x1b\[([0-9;]*)m/g; let last=0, m;
  while((m=re.exec(raw))!==null){ out+=escHtml(raw.slice(last,m.index)); last=re.lastIndex; const codes=m[1].split(';').map(Number); if(codes.includes(0)||m[1]===''){if(open){out+='</span>';open=false;}continue;} if(codes.includes(38)&&codes[codes.indexOf(38)+1]===2){const idx=codes.indexOf(38),r=codes[idx+2]||255,g=codes[idx+3]||255,b=codes[idx+4]||255;if(open)out+='</span>';out+=`<span style="color:rgb(${r},${g},${b});text-shadow:0 0 8px rgba(${r},${g},${b},0.45);font-weight:700;">`;open=true;} else if(codes.includes(97)){if(open)out+='</span>';out+='<span style="color:#ffffff;font-weight:700;text-shadow:0 0 6px rgba(255,255,255,0.35);">';open=true;} }
  out+=escHtml(raw.slice(last)); if(open) out+='</span>';
  out=out.replace(/^(\d{4}-[A-Za-z]{3}-\d{2}\s[\d:.]+)/,'<span class="bn-ts">[$1]</span>');
  out=out.replace(/(\[NEURAL-AI\]|ResMLP-6-16-8-1|BLOCNERO)/g,'<span class="bn-ai">$1</span>');
  out=out.replace(/(Available balance|Total balance|Wallet opened|Synchronizing|abLoc[0-9A-Za-z]+)/g,'<span class="bn-ok">$1</span>');
  out=out.replace(/\b(ERROR|FATAL|Failed|Invalid)\b/g,'<span class="bn-badge bn-err">$1</span>');
  const cls=/ERROR|FATAL|Failed/.test(raw)?'err':(/NEURAL|BLOCNERO|ResMLP/.test(raw)?'ai':(/Available balance|abLoc|opened/.test(raw)?'ok':''));
  return '<div class="log-row '+cls+'">'+(out||'&nbsp;')+'</div>';
}
async function poll(){
  try{
    const r=await fetch('/api/state'); const j=await r.json();
    logEl.innerHTML=(j.logs||[]).map(ansiLineToHtml).join('');
    if(autoScroll) logEl.scrollTop=logEl.scrollHeight;
    const pill=document.getElementById('rpc-pill');
    if(j.rpc&&j.rpc.ok){
      pill.textContent='DAEMON ONLINE :2186'; pill.className='pill';
      document.getElementById('st-height').textContent=j.rpc.height.toLocaleString();
    } else { pill.textContent='CONNECTING :2186...'; pill.className='pill off'; }
  }catch(e){}
}
setInterval(poll,1000); poll();
</script>
</body>
</html>
"""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        if self.path == "/api/state":
            with LOG_LOCK:
                logs = list(LOG_RING)[-300:]
            payload = json.dumps({"logs": logs, "rpc": query_daemon_rpc()}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML_PAGE.encode("utf-8"))

    def do_POST(self):
        if self.path == "/api/cmd":
            ln = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(ln).decode("utf-8", errors="replace")
            try:
                cmd = json.loads(body).get("cmd", "")
            except Exception:
                cmd = ""
            ok = send_cmd(cmd)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": ok}).encode("utf-8"))
            return
        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    start_wallet()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(
        target=lambda: (time.sleep(0.8), subprocess.Popen(["cmd", "/c", "start", "", "msedge.exe", f"--app=http://127.0.0.1:{PORT}/"])),
        daemon=True,
    ).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if PROC and PROC.poll() is None:
            PROC.terminate()
