#pragma once

#include <atomic>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <iostream>
#include <mutex>
#include <sstream>
#include <streambuf>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#  ifndef WIN32_LEAN_AND_MEAN
#    define WIN32_LEAN_AND_MEAN
#  endif
#  include <winsock2.h>
#  include <ws2tcpip.h>
#  include <windows.h>
#  include <shellapi.h>
#  include <shlobj.h>
#  ifdef interface
#    undef interface
#  endif
#else
#  include <arpa/inet.h>
#  include <netinet/in.h>
#  include <sys/socket.h>
#  include <unistd.h>
#endif

namespace Common {
namespace CyberGui {

enum class Mode {
  Daemon = 0,
  Service = 1,
  Wallet = 2
};

inline std::mutex& logMutex() {
  static std::mutex m;
  return m;
}

inline std::deque<std::string>& logRing() {
  static std::deque<std::string> q;
  return q;
}

inline std::string& lineBuf() {
  static std::string b;
  return b;
}

inline void appendLog(const std::string& s) {
  std::lock_guard<std::mutex> lk(logMutex());
  std::string& buf = lineBuf();
  buf += s;
  size_t pos = 0;
  while (true) {
    size_t nl = buf.find('\n', pos);
    if (nl == std::string::npos) {
      buf = buf.substr(pos);
      break;
    }
    std::string line = buf.substr(pos, nl - pos);
    while (!line.empty() && line.back() == '\r') line.pop_back();
    logRing().push_back(line);
    if (logRing().size() > 2000) logRing().pop_front();
    pos = nl + 1;
  }
}

class CoutTeeBuf : public std::streambuf {
public:
  explicit CoutTeeBuf(std::streambuf* orig) : m_orig(orig) {}
protected:
  int overflow(int c) override {
    if (c != EOF) {
      char ch = static_cast<char>(c);
      if (m_orig) m_orig->sputc(ch);
      std::lock_guard<std::mutex> lk(logMutex());
      if (ch == '\n') {
        std::string line = m_cur;
        while (!line.empty() && line.back() == '\r') line.pop_back();
        logRing().push_back(line);
        if (logRing().size() > 2000) logRing().pop_front();
        m_cur.clear();
      } else {
        m_cur.push_back(ch);
      }
    }
    return c;
  }
  int sync() override {
    return m_orig ? m_orig->pubsync() : 0;
  }
private:
  std::streambuf* m_orig;
  std::string m_cur;
};

inline std::string jsonEscape(const std::string& s) {
  std::string out;
  out.reserve(s.size() + 16);
  for (unsigned char c : s) {
    switch (c) {
      case '"':  out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char b[8];
          snprintf(b, sizeof(b), "\\u%04x", c);
          out += b;
        } else {
          out.push_back(static_cast<char>(c));
        }
    }
  }
  return out;
}

inline std::function<void(const std::string&)>& cmdCallback() {
  static std::function<void(const std::string&)> cb;
  return cb;
}

inline std::function<std::string()>& statsCallback() {
  static std::function<std::string()> cb;
  return cb;
}

inline void setCommandCallback(std::function<void(const std::string&)> cb) {
  cmdCallback() = std::move(cb);
}

inline void setStatsCallback(std::function<std::string()> cb) {
  statsCallback() = std::move(cb);
}

inline std::string buildHtml(Mode mode) {
  const char* title = (mode == Mode::Daemon)
    ? "BLOC NERO (BCN) Daemon // Neural Node"
    : (mode == Mode::Service ? "BLOC NERO (BCN) Service // Wallet RPC Gateway"
                             : "BLOC NERO (BCN) Wallet // CLI &amp; Neural Terminal");
  const char* h1 = (mode == Mode::Daemon)
    ? "BLOC<span>NERO</span> DAEMON &bull; CYBERNETIC NODE"
    : (mode == Mode::Service ? "BLOC<span>NERO</span> SERVICE &bull; WALLET RPC GATEWAY"
                             : "BLOC<span>NERO</span> WALLET &bull; CYBER CLI TERMINAL");
  const char* sub = (mode == Mode::Daemon)
    ? "BLOCNEROd.exe &bull; Native C++ Cyber GUI &bull; RPC :2186"
    : (mode == Mode::Service ? "BLOCNERO-service.exe &bull; Native C++ Cyber GUI &bull; RPC :8170"
                             : "BLOCNEROWallet.exe &bull; Native C++ Cyber GUI &bull; Daemon :2186");
  const char* holoLbl = (mode == Mode::Daemon)
    ? "3D HOLO-CORE &bull; NODE AI"
    : (mode == Mode::Service ? "3D HOLO-CORE &bull; GATEWAY AI" : "3D HOLO-CORE &bull; WALLET AI");
  const char* logHdr = (mode == Mode::Daemon)
    ? "LIVE DAEMON TELEMETRY &amp; P2P STREAM"
    : (mode == Mode::Service ? "LIVE WALLET SERVICE TELEMETRY &amp; TX STREAM"
                             : "LIVE WALLET TERMINAL &amp; NEURAL STREAM");

  std::string statsHtml;
  std::string cmdsHtml;
  if (mode == Mode::Daemon) {
    statsHtml =
      "<div class=\"stat-row\"><span>Height</span><b id=\"st-1\">--</b></div>"
      "<div class=\"stat-row\"><span>Difficulty</span><b id=\"st-2\">--</b></div>"
      "<div class=\"stat-row\"><span>RandomX Block 5</span><b id=\"st-3\">--</b></div>";
    cmdsHtml =
      "<div class=\"quick-cmds\">"
      "<button class=\"btn\" onclick=\"sendCmd('status')\">status</button>"
      "<button class=\"btn\" onclick=\"sendCmd('neural')\">neural</button>"
      "<button class=\"btn\" onclick=\"sendCmd('status')\">status</button>"
      "<button class=\"btn\" onclick=\"sendCmd('print_pl')\">peers</button>"
      "<button class=\"btn\" onclick=\"sendCmd('help')\">help</button>"
      "</div>";
  } else if (mode == Mode::Service) {
    statsHtml =
      "<div class=\"stat-row\"><span>Available Balance</span><b id=\"st-1\">--</b></div>"
      "<div class=\"stat-row\"><span>Locked Amount</span><b id=\"st-2\">--</b></div>"
      "<div class=\"stat-row\"><span>Mixin Privacy</span><b id=\"st-3\">&ge; 3 (Active)</b></div>";
  } else {
    statsHtml =
      "<div class=\"stat-row\"><span>Daemon Height</span><b id=\"st-1\">--</b></div>"
      "<div class=\"stat-row\"><span>Available</span><b id=\"st-2\">--</b></div>"
      "<div class=\"stat-row\"><span>Mixin Privacy</span><b id=\"st-3\">&ge; 3 (Active)</b></div>";
    cmdsHtml =
      "<div class=\"quick-cmds\">"
      "<button class=\"btn\" onclick=\"sendCmd('balance')\">balance</button>"
      "<button class=\"btn\" onclick=\"sendCmd('address')\">address</button>"
      "<button class=\"btn\" onclick=\"sendCmd('neural')\">neural</button>"
      "<button class=\"btn\" onclick=\"sendCmd('status')\">status</button>"
      "<button class=\"btn\" onclick=\"sendCmd('help')\">help</button>"
      "</div>";
  }

  std::string cmdBarHtml = (mode == Mode::Service) ? "" :
    "<div class=\"cmd-bar\">"
    "<input id=\"cmd-inp\" placeholder=\"Type command (e.g. status, balance, neural, status, help)...\" onkeydown=\"if(event.key==='Enter')sendInput()\" />"
    "<button class=\"btn\" onclick=\"sendInput()\">Send</button>"
    "</div>";

  std::string html = R"HTML(<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>)HTML";
  html += title;
  html += R"HTML(</title>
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
        <h1>)HTML";
  html += h1;
  html += R"HTML(</h1>
        <div style="font-size:11.5px;color:var(--muted);">)HTML";
  html += sub;
  html += R"HTML(</div>
      </div>
    </div>
    <div id="rpc-pill" class="pill off">ONLINE</div>
  </div>
  <div class="grid">
    <div class="panel">
      <div class="holo-box">
        <canvas id="holo-canvas" width="260" height="150"></canvas>
        <div style="font-size:11px;font-weight:700;color:var(--accent);letter-spacing:1.2px;margin-top:4px;">)HTML";
  html += holoLbl;
  html += R"HTML(</div>
      </div>
      <canvas id="neural-canvas" width="288" height="90" style="width:100%;height:90px;border-radius:8px;background:#06070a;border:1px solid rgba(242,104,34,0.3);"></canvas>
      )HTML";
  html += statsHtml;
  html += cmdsHtml;
  html += R"HTML(
    </div>
    <div class="panel">
      <div class="log-hdr">
        <span style="font-size:13px;font-weight:700;color:var(--accent);">)HTML";
  html += logHdr;
  html += R"HTML(</span>
        <div style="display:flex;gap:6px;">
          <button class="btn" onclick="scrollTopLogs()">Top</button>
          <button class="btn" onclick="scrollBotLogs()">Bottom</button>
        </div>
      </div>
      <div id="logs">Initializing BLOC NERO (BCN) Native Cyber GUI...</div>
      )HTML";
  html += cmdBarHtml;
  html += R"HTML(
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
function sendInput(){ const inp=document.getElementById('cmd-inp'); if(!inp||!inp.value.trim())return; sendCmd(inp.value); inp.value=''; }
function escHtml(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function ansiLineToHtml(raw){
  let out='', open=false; const re=/\x1b\[([0-9;]*)m/g; let last=0, m;
  while((m=re.exec(raw))!==null){ out+=escHtml(raw.slice(last,m.index)); last=re.lastIndex; const codes=m[1].split(';').map(Number); if(codes.includes(0)||m[1]===''){if(open){out+='</span>';open=false;}continue;} if(codes.includes(38)&&codes[codes.indexOf(38)+1]===2){const idx=codes.indexOf(38),r=codes[idx+2]||255,g=codes[idx+3]||255,b=codes[idx+4]||255;if(open)out+='</span>';out+=`<span style="color:rgb(${r},${g},${b});text-shadow:0 0 8px rgba(${r},${g},${b},0.45);font-weight:700;">`;open=true;} else if(codes.includes(97)){if(open)out+='</span>';out+='<span style="color:#ffffff;font-weight:700;text-shadow:0 0 6px rgba(255,255,255,0.35);">';open=true;} }
  out+=escHtml(raw.slice(last)); if(open) out+='</span>';
  out=out.replace(/^(\d{4}-[A-Za-z]{3}-\d{2}\s[\d:.]+)/,'<span class="bn-ts">[$1]</span>');
  out=out.replace(/\b(INFO)\b/,'<span class="bn-badge bn-info">SYS</span>');
  out=out.replace(/\b(ERROR|FATAL)\b/g,'<span class="bn-badge bn-err">$1</span>');
  out=out.replace(/(\[NEURAL-AI\]|ResMLP-6-16-8-1|BLOCNERO)/g,'<span class="bn-ai">$1</span>');
  out=out.replace(/(Core initialized OK|P2p server initialized OK|Core rpc server started ok|Successfully synchronized|Available balance|abLoc[0-9A-Za-z]+|SUCCEEDED)/g,'<span class="bn-ok">$1</span>');
  const cls=/ERROR|FATAL/.test(raw)?'err':(/NEURAL|BLOCNERO|ResMLP/.test(raw)?'ai':(/OK|synchronized|Available|abLoc|SUCCEEDED/.test(raw)?'ok':''));
  return '<div class="log-row '+cls+'">'+(out||'&nbsp;')+'</div>';
}
async function poll(){
  try{
    const r=await fetch('/api/state'); const j=await r.json();
    logEl.innerHTML=(j.logs||[]).map(ansiLineToHtml).join('');
    if(autoScroll) logEl.scrollTop=logEl.scrollHeight;
    const pill=document.getElementById('rpc-pill');
    if(j.rpc&&j.rpc.ok){
      pill.textContent=j.rpc.label||'ONLINE'; pill.className='pill';
      if(j.rpc.s1!==undefined) document.getElementById('st-1').textContent=j.rpc.s1;
      if(j.rpc.s2!==undefined) document.getElementById('st-2').textContent=j.rpc.s2;
      if(j.rpc.s3!==undefined) document.getElementById('st-3').textContent=j.rpc.s3;
    } else { pill.textContent='INITIALIZING...'; pill.className='pill off'; }
  }catch(e){}
}
setInterval(poll,1000); poll();
</script>
</body>
</html>
)HTML";
  return html;
}

inline void openWindow(uint16_t port, Mode mode) {
#ifdef _WIN32
  const char* cmdLine = GetCommandLineA();
  if (cmdLine && strstr(cmdLine, "--no-gui") != nullptr) {
    return;
  }
  const char* edgePaths[2] = {
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"
  };
  const char* edgeExe = nullptr;
  for (const char* ep : edgePaths) {
    if (GetFileAttributesA(ep) != INVALID_FILE_ATTRIBUTES) {
      edgeExe = ep;
      break;
    }
  }
  char url[128];
  snprintf(url, sizeof(url), "http://127.0.0.1:%u/", static_cast<unsigned>(port));
  if (edgeExe) {
    char localApp[MAX_PATH] = {0};
    if (SUCCEEDED(SHGetFolderPathA(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, localApp))) {
      std::string appDir = std::string(localApp) + "\\BLOCNERO";
      CreateDirectoryA(appDir.c_str(), nullptr);
      appDir += "\\CyberApp_" + std::to_string(static_cast<int>(mode)) + "_" + std::to_string(port);
      CreateDirectoryA(appDir.c_str(), nullptr);
      std::string params = "--user-data-dir=\"" + appDir + "\" --no-first-run --no-default-browser-check --window-size=1280,820 --app=" + std::string(url);
      ShellExecuteA(nullptr, "open", edgeExe, params.c_str(), nullptr, SW_SHOWNORMAL);
    } else {
      ShellExecuteA(nullptr, "open", url, nullptr, nullptr, SW_SHOWNORMAL);
    }
  } else {
    ShellExecuteA(nullptr, "open", url, nullptr, nullptr, SW_SHOWNORMAL);
  }
  if (HWND hCon = GetConsoleWindow()) {
    ShowWindow(hCon, SW_HIDE);
  }
#else
  char cmd[256];
  snprintf(cmd, sizeof(cmd), "xdg-open 'http://127.0.0.1:%u/' >/dev/null 2>&1 &", static_cast<unsigned>(port));
  (void)system(cmd);
#endif
}

inline void start(uint16_t port, Mode mode) {
  /* Pure CLI No-GUI build: never open web UI, never hide console, never tee stdout */
  (void)port;
  (void)mode;
  return;
}

inline void start_disabled_unused(uint16_t port, Mode mode) {
  static std::atomic<bool> s_started{false};
  if (s_started.exchange(true)) return;

  static CoutTeeBuf s_tee(std::cout.rdbuf());
  std::cout.rdbuf(&s_tee);

  std::thread([port, mode]() {
#ifdef _WIN32
    WSADATA wsa{};
    WSAStartup(MAKEWORD(2, 2), &wsa);
    SOCKET srv = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (srv == INVALID_SOCKET) return;
    int opt = 1;
    setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&opt), sizeof(opt));
#else
    int srv = socket(AF_INET, SOCK_STREAM, 0);
    if (srv < 0) return;
    int opt = 1;
    setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
#endif
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(port);
    if (bind(srv, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0 || listen(srv, 16) != 0) {
#ifdef _WIN32
      closesocket(srv);
#else
      close(srv);
#endif
      return;
    }

    openWindow(port, mode);
    const std::string htmlPage = buildHtml(mode);

    while (true) {
#ifdef _WIN32
      SOCKET cli = accept(srv, nullptr, nullptr);
      if (cli == INVALID_SOCKET) continue;
#else
      int cli = accept(srv, nullptr, nullptr);
      if (cli < 0) continue;
#endif
      std::string req;
      char buf[4096];
      int n = recv(cli, buf, sizeof(buf) - 1, 0);
      if (n > 0) {
        buf[n] = '\0';
        req.assign(buf, n);
        size_t hdrEnd = req.find("\r\n\r\n");
        if (hdrEnd != std::string::npos) {
          size_t clPos = req.find("Content-Length:");
          if (clPos == std::string::npos) clPos = req.find("content-length:");
          if (clPos != std::string::npos && clPos < hdrEnd) {
            size_t cl = static_cast<size_t>(atoi(req.c_str() + clPos + 15));
            while (req.size() < hdrEnd + 4 + cl) {
              int m = recv(cli, buf, sizeof(buf) - 1, 0);
              if (m <= 0) break;
              req.append(buf, m);
            }
          }
        }
        bool isPostCmd = (req.rfind("POST /api/cmd", 0) == 0);
        bool isState = (req.rfind("GET /api/state", 0) == 0);
        std::string respHdr;
        std::string respBody;
        if (isPostCmd) {
          size_t hdrEnd2 = req.find("\r\n\r\n");
          std::string body = (hdrEnd2 != std::string::npos) ? req.substr(hdrEnd2 + 4) : "";
          std::string cmd;
          size_t kp = body.find("\"cmd\"");
          if (kp != std::string::npos) {
            size_t q1 = body.find('"', kp + 5);
            if (q1 != std::string::npos) {
              size_t q2 = body.find('"', q1 + 1);
              if (q2 != std::string::npos) cmd = body.substr(q1 + 1, q2 - q1 - 1);
            }
          }
          if (!cmd.empty()) {
            appendLog("[CLI >] " + cmd);
            if (cmdCallback()) cmdCallback()(cmd);
          }
          respBody = "{\"ok\":true}";
          respHdr = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + std::to_string(respBody.size()) + "\r\n\r\n";
        } else if (isState) {
          std::string rpcJson = statsCallback() ? statsCallback()() : "{\"ok\":true,\"label\":\"ONLINE\"}";
          respBody = "{\"logs\":[";
          {
            std::lock_guard<std::mutex> lk(logMutex());
            size_t st = (logRing().size() > 300) ? (logRing().size() - 300) : 0;
            for (size_t i = st; i < logRing().size(); ++i) {
              if (i > st) respBody.push_back(',');
              respBody.push_back('"');
              respBody += jsonEscape(logRing()[i]);
              respBody.push_back('"');
            }
          }
          respBody += "],\"rpc\":" + rpcJson + "}";
          respHdr = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + std::to_string(respBody.size()) + "\r\n\r\n";
        } else {
          respBody = htmlPage;
          respHdr = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\nContent-Length: " + std::to_string(respBody.size()) + "\r\n\r\n";
        }
        send(cli, respHdr.data(), static_cast<int>(respHdr.size()), 0);
        send(cli, respBody.data(), static_cast<int>(respBody.size()), 0);
      }
#ifdef _WIN32
      closesocket(cli);
#else
      close(cli);
#endif
    }
  }).detach();
}

} // namespace CyberGui
} // namespace Common
