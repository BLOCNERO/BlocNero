import http.server
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import deque

MINER_DIR = r"E:\blocuniverse\BLOCNERO-gui-miner\miner"
FALLBACK_EXE = r"E:\blocuniverse\BLOCNERO-releases\_live_test_win64\fantasyminer.exe"
EXE_PATH = os.path.join(MINER_DIR, "fantasyminer.exe")
CONFIG_PATH = os.path.join(MINER_DIR, "config.json")
GUI_CFG_PATH = os.path.join(MINER_DIR, "miner_gui_config.json")
LOG_FILE = os.path.join(MINER_DIR, "fantasy_live.log")
PORT = 8075

DEFAULT_CFG = {
    "pool": "127.0.0.1:6666",
    "wallet": "bcn195mqWEBRx6ASXaaBE7NViYnRT8VGPVckAEEZ46N5Nj5rNVgecJoPNfEHDaipr8UbpJ7VSNMXU4SagYpxDrpxQRiFx27acH4",
    "worker": "bcn_rig1",
    "algo": "rx/0",
    "threads": 0,
    "cuda": True,
}


def load_gui_cfg():
    cfg = dict(DEFAULT_CFG)
    try:
        if os.path.exists(GUI_CFG_PATH):
            with open(GUI_CFG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    cfg.update(data)
    except Exception as e:
        append_log(f"[CFG ERR] {e}")
    return cfg


def save_gui_cfg(data: dict):
    cfg = load_gui_cfg()
    for k in ("pool", "wallet", "worker", "algo"):
        if k in data and str(data[k]).strip():
            cfg[k] = str(data[k]).strip()
    if "threads" in data:
        try:
            cfg["threads"] = max(0, int(data["threads"]))
        except Exception:
            pass
    if "cuda" in data:
        cfg["cuda"] = bool(data["cuda"])
    with open(GUI_CFG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    return cfg

LOG_RING = deque(maxlen=2000)
LOG_LOCK = threading.Lock()
PROC = None
PROC_LOCK = threading.Lock()
STATS_LOCK = threading.Lock()
BACKENDS_PATH = "/2/backends"
BACKENDS_ENABLED = True
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
SPEED_RE = re.compile(
    r"speed\s+10s/60s/15m\s+([0-9.]+|n/a)\s+([0-9.]+|n/a)\s+([0-9.]+|n/a)\s+([kMG]?H/s)(?:\s+max\s+([0-9.]+)\s+([kMG]?H/s))?",
    re.IGNORECASE,
)
ACC_RE = re.compile(r"accepted\s*\((\d+)/(\d+)\)(?:\s+diff\s+([0-9.kMG]+))?(?:\s+\((\d+)\s*ms\))?", re.IGNORECASE)
JOB_RE = re.compile(r"new job from\s+(\S+)\s+diff\s+([0-9.kMG]+)\s+algo\s+(\S+)", re.IGNORECASE)
START_TS = 0.0

LIVE_STATS = {
    "hr10s": 0.0,
    "hr60s": 0.0,
    "hr15m": 0.0,
    "hr_max": 0.0,
    "unit": "H/s",
    "algo": "--",
    "pool": "--",
    "diff": "--",
    "latency_ms": None,
    "accepted": 0,
    "rejected": 0,
    "total": 0,
    "threads": 0,
}


def _to_hs(val_str: str, unit: str) -> float:
    if not val_str or val_str.lower() == "n/a":
        return 0.0
    v = float(val_str)
    u = (unit or "H/s").lower()
    if u.startswith("kh"):
        return v * 1e3
    if u.startswith("mh"):
        return v * 1e6
    if u.startswith("gh"):
        return v * 1e9
    return v


def parse_log_line(raw: str):
    clean = ANSI_RE.sub("", raw).strip()
    if not clean:
        return
    with STATS_LOCK:
        m = SPEED_RE.search(clean)
        if m:
            unit = m.group(4) or "H/s"
            h10 = _to_hs(m.group(1), unit)
            h60 = _to_hs(m.group(2), unit)
            h15 = _to_hs(m.group(3), unit)
            hmax = _to_hs(m.group(5), m.group(6) or unit) if m.group(5) else max(LIVE_STATS["hr_max"], h10)
            LIVE_STATS["hr10s"] = h10
            if h60 > 0:
                LIVE_STATS["hr60s"] = h60
            if h15 > 0:
                LIVE_STATS["hr15m"] = h15
            if hmax > 0:
                LIVE_STATS["hr_max"] = max(LIVE_STATS["hr_max"], hmax)
            return
        m = ACC_RE.search(clean)
        if m:
            LIVE_STATS["accepted"] = int(m.group(1))
            LIVE_STATS["rejected"] = int(m.group(2))
            LIVE_STATS["total"] = LIVE_STATS["accepted"] + LIVE_STATS["rejected"]
            if m.group(3):
                LIVE_STATS["diff"] = m.group(3)
            if m.group(4):
                LIVE_STATS["latency_ms"] = int(m.group(4))
            return
        m = JOB_RE.search(clean)
        if m:
            LIVE_STATS["pool"] = m.group(1)
            LIVE_STATS["diff"] = m.group(2)
            LIVE_STATS["algo"] = m.group(3)
            return
        if "READY threads" in clean:
            tm = re.search(r"(\d+)\s+threads", clean)
            if tm:
                LIVE_STATS["threads"] = int(tm.group(1))


def append_log(line: str):
    parse_log_line(line)
    with LOG_LOCK:
        LOG_RING.append(line.rstrip("\r\n"))


def kill_existing_miners():
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", "fantasyminer.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=3,
            )
        except Exception:
            pass


def stop_miner():
    global PROC
    with PROC_LOCK:
        if PROC is not None and PROC.poll() is None:
            try:
                PROC.terminate()
                PROC.wait(timeout=3)
            except Exception:
                try:
                    PROC.kill()
                except Exception:
                    pass
        PROC = None
    kill_existing_miners()


def start_miner():
    global PROC, START_TS
    with PROC_LOCK:
        if PROC is not None and PROC.poll() is None:
            return
        kill_existing_miners()
        cfg = load_gui_cfg()
        with STATS_LOCK:
            LIVE_STATS.update({
                "hr10s": 0.0, "hr60s": 0.0, "hr15m": 0.0, "hr_max": 0.0,
                "algo": cfg.get("algo", "--"), "pool": cfg.get("pool", "--"),
                "diff": "--", "latency_ms": None, "accepted": 0, "rejected": 0, "total": 0, "threads": 0,
            })
        START_TS = time.time()
        try:
            with open(LOG_FILE, "w", encoding="utf-8") as lf:
                lf.write("")
        except Exception:
            pass
        exe_to_run = EXE_PATH
        args = [
            exe_to_run,
            "--no-tui",
            "--print-time=10",
            f"--log-file={LOG_FILE}",
            "--http-enabled",
            "--http-host=127.0.0.1",
            "--http-port=16000",
            "-o", cfg["pool"],
            "-a", cfg["algo"],
            "-u", cfg["wallet"],
            "-p", cfg["worker"],
        ]
        if cfg.get("cuda", True):
            args.append("--cuda")
        if int(cfg.get("threads", 0)) > 0:
            args += ["-t", str(int(cfg["threads"]))]
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            try:
                PROC = subprocess.Popen(
                    args,
                    cwd=MINER_DIR,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=flags,
                )
            except OSError:
                if os.path.exists(FALLBACK_EXE):
                    args[0] = FALLBACK_EXE
                    PROC = subprocess.Popen(
                        args,
                        cwd=os.path.dirname(FALLBACK_EXE),
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        creationflags=flags,
                    )
                else:
                    raise
            append_log("[FANTASY MINER CYBER GUI] Started %s (PID %d)" % (os.path.basename(args[0]), PROC.pid))

            def log_tailer():
                pos = 0
                while PROC and PROC.poll() is None:
                    try:
                        if os.path.exists(LOG_FILE):
                            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
                                lf.seek(pos)
                                chunk = lf.read()
                                if chunk:
                                    pos = lf.tell()
                                    for ln in chunk.splitlines():
                                        append_log(ln)
                    except Exception:
                        pass
                    time.sleep(0.35)

            def reader():
                try:
                    for raw in PROC.stdout:
                        if not os.path.exists(LOG_FILE):
                            append_log(raw)
                        else:
                            parse_log_line(raw)
                except Exception as e:
                    append_log(f"[READER ERR] {e}")

            threading.Thread(target=log_tailer, daemon=True).start()
            threading.Thread(target=reader, daemon=True).start()
        except OSError as e:
            if getattr(e, "winerror", 0) == 740:
                append_log("[FANTASY MINER CYBER GUI] Administrator elevation required for MSR/HugePages (WinError 740).")
                append_log("[FANTASY MINER CYBER GUI] Run FantasyMiner-GUI.bat as Administrator, or click [Elevate (MSR)] in the HUD.")
            else:
                append_log(f"[FANTASY MINER ERR] {e}")


def send_key(k: str):
    with PROC_LOCK:
        if PROC and PROC.poll() is None and PROC.stdin:
            try:
                PROC.stdin.write(k[:1])
                PROC.stdin.flush()
                append_log(f"[KEY >] {k[:1]}")
                return True
            except Exception as e:
                append_log(f"[KEY ERR] {e}")
    return False


def query_miner_api():
    with STATS_LOCK:
        snap = dict(LIVE_STATS)
    proc_running = False
    with PROC_LOCK:
        proc_running = (PROC is not None and PROC.poll() is None)
    uptime_fallback = int(time.time() - START_TS) if (proc_running and START_TS > 0) else 0
    out = {
        "ok": proc_running,
        "http_ok": False,
        "running": proc_running,
        "hashrate": snap["hr10s"],
        "hr60s": snap["hr60s"],
        "hr15m": snap["hr15m"],
        "hr_max": snap["hr_max"],
        "cpu_hr": None,
        "cuda_hr": None,
        "algo": snap["algo"],
        "pool": snap["pool"],
        "diff": snap["diff"],
        "latency_ms": snap["latency_ms"],
        "accepted": snap["accepted"],
        "rejected": snap["rejected"],
        "total": snap["total"],
        "threads": snap["threads"],
        "uptime": uptime_fallback,
    }
    try:
        with urllib.request.urlopen("http://127.0.0.1:16000/2/summary", timeout=1.0) as resp:
            j = json.loads(resp.read().decode("utf-8", errors="replace"))
            hr = (j.get("hashrate") or {}).get("total") or [0, 0, 0]
            hmax = (j.get("hashrate") or {}).get("highest")
            res = j.get("results") or {}
            conn = j.get("connection") or {}
            out["ok"] = True
            out["http_ok"] = True
            out["hashrate"] = float(hr[0] or snap["hr10s"] or 0.0)
            out["hr60s"] = float((hr[1] if len(hr) > 1 else 0) or snap["hr60s"] or 0.0)
            out["hr15m"] = float((hr[2] if len(hr) > 2 else 0) or snap["hr15m"] or 0.0)
            out["hr_max"] = float(hmax or snap["hr_max"] or out["hashrate"] or 0.0)
            out["algo"] = j.get("algo") or snap["algo"]
            out["pool"] = conn.get("pool") or snap["pool"]
            out["diff"] = conn.get("diff") or snap["diff"]
            if conn.get("avg_time") is not None:
                out["latency_ms"] = conn.get("ping") or snap["latency_ms"]
            acc = int(res.get("shares_good", 0))
            tot = int(res.get("shares_total", 0))
            out["accepted"] = max(acc, snap["accepted"])
            out["total"] = max(tot, snap["total"])
            out["rejected"] = max(0, out["total"] - out["accepted"])
            out["uptime"] = int(j.get("uptime", uptime_fallback) or uptime_fallback)
    except Exception:
        pass
    if out["http_ok"] and BACKENDS_ENABLED:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:16000{BACKENDS_PATH}", timeout=0.6) as resp:
                backends = json.loads(resp.read().decode("utf-8", errors="replace"))
                if isinstance(backends, list):
                    for b in backends:
                        btype = (b.get("type") or "").lower()
                        bhr = ((b.get("hashrate") or [0])[0]) or 0.0
                        if btype == "cpu":
                            out["cpu_hr"] = float(bhr)
                            if not out["threads"]:
                                out["threads"] = len(b.get("threads") or [])
                        elif btype == "cuda":
                            out["cuda_hr"] = float(bhr)
        except urllib.error.HTTPError as he:
            if he.code == 404:
                globals()["BACKENDS_ENABLED"] = False
        except Exception:
            pass
    return out


HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>FANTASY MINER v5.0 // Cybernetic Neural Telemetry</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='22' fill='%2304060c'/%3E%3Cpath d='M28 18 H76 V32 H44 V46 H68 V60 H44 V84 H28 Z' fill='%2300e5ff'/%3E%3Ccircle cx='72' cy='72' r='10' fill='%23a855f7'/%3E%3C/svg%3E">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Share+Tech+Mono&display=swap">
<style>
  :root { --bg:#04060c; --card:rgba(10,14,24,0.9); --accent:#00e5ff; --purple:#a855f7; --green:#22c55e; --text:#f3f4f6; --muted:#9ca3af; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:'Orbitron','Segoe UI',sans-serif; overflow:hidden; height:100vh; display:flex; flex-direction:column; }
  body::after { content:''; position:fixed; inset:0; pointer-events:none; z-index:99; background:repeating-linear-gradient(0deg, rgba(0,229,255,0.015) 0px, rgba(0,229,255,0.015) 1px, transparent 1px, transparent 3px); }
  #bg-canvas { position:fixed; inset:0; width:100vw; height:100vh; z-index:0; pointer-events:none; }
  .wrap { position:relative; z-index:2; display:flex; flex-direction:column; height:100vh; padding:14px 18px; gap:12px; }
  .topbar { display:flex; align-items:center; justify-content:space-between; background:var(--card); border:1px solid rgba(0,229,255,0.45); border-radius:12px; padding:10px 16px; }
  .brand { display:flex; align-items:center; gap:14px; }
  .brand h1 { font-size:18px; letter-spacing:1.2px; }
  .brand h1 span { color:var(--accent); }
  .brand h1 em { color:var(--purple); font-style:normal; }
  .pill { padding:4px 12px; border-radius:999px; font-size:12px; font-weight:700; border:1px solid rgba(34,197,94,0.5); background:rgba(34,197,94,0.14); color:var(--green); }
  .pill.off { border-color:rgba(0,229,255,0.5); background:rgba(0,229,255,0.14); color:var(--accent); }
  .grid { display:grid; grid-template-columns: 320px 1fr; gap:12px; flex:1; min-height:0; }
  .panel { background:var(--card); border:1px solid rgba(0,229,255,0.38); border-radius:12px; padding:14px; display:flex; flex-direction:column; gap:10px; min-height:0; }
  .holo-box { display:flex; flex-direction:column; align-items:center; padding:8px; background:radial-gradient(circle, rgba(0,229,255,0.16), rgba(6,7,11,0.92) 72%); border:1px solid rgba(168,85,247,0.45); border-radius:10px; }
  .stat-row { display:flex; justify-content:space-between; font-size:12.5px; padding:7px 9px; background:rgba(6,7,11,0.65); border-radius:6px; border:1px solid rgba(255,255,255,0.06); }
  .stat-row b { color:var(--accent); font-family:'Share Tech Mono',Consolas,monospace; font-size:13.5px; }
  .quick-cmds { display:flex; flex-wrap:wrap; gap:6px; }
  .log-hdr { display:flex; justify-content:space-between; align-items:center; }
  .btn { background:rgba(0,229,255,0.14); color:#fff; border:1px solid rgba(0,229,255,0.5); border-radius:6px; padding:5px 11px; font-size:11.5px; font-weight:600; cursor:pointer; font-family:'Orbitron','Segoe UI',sans-serif; }
  .btn:hover { background:var(--accent); color:#04060c; }
  #logs { flex:1; min-height:0; overflow-y:auto; background:radial-gradient(circle at 50% 0%, rgba(0,229,255,0.08), #040508 70%); border:1px solid rgba(0,229,255,0.42); border-radius:8px; padding:10px 12px; font-family:'Share Tech Mono',Consolas,monospace; font-size:12.5px; line-height:1.55; color:#d1d5db; user-select:text; box-shadow:inset 0 0 28px rgba(0,0,0,0.85); }
  .log-row { padding:2px 8px; border-left:2px solid rgba(0,229,255,0.28); margin-bottom:2px; white-space:pre-wrap; word-break:break-word; }
  .log-row.ok { border-left-color:#22c55e; background:rgba(34,197,94,0.04); }
  .log-row.ai { border-left-color:#a855f7; background:rgba(168,85,247,0.06); }
  .log-row.err { border-left-color:#ef4444; background:rgba(239,68,68,0.08); }
  .bn-ts { color:#64748b; margin-right:6px; }
  .bn-ok { color:#22c55e; font-weight:700; text-shadow:0 0 8px rgba(34,197,94,0.55); }
  .bn-ai { color:#00e5ff; font-weight:700; text-shadow:0 0 8px rgba(0,229,255,0.7); }
  .bn-err { color:#ef4444; background:rgba(239,68,68,0.14); border:1px solid rgba(239,68,68,0.45); font-weight:700; padding:0 5px; border-radius:4px; }
</style>
</head>
<body>
<canvas id="bg-canvas"></canvas>
<div class="wrap">
  <div class="topbar">
    <div class="brand">
      <canvas id="flag-canvas" width="176" height="76"></canvas>
      <div>
        <h1><span>FANTASY</span> <em>MINER</em> v5.0 &bull; LIVE TELEMETRY</h1>
        <div style="font-size:11.5px;color:var(--muted);">ResMLP-6-16-8-1 Neural Engine &bull; Dual-Stream CUDA + CPU &bull; HTTP :16000</div>
      </div>
    </div>
    <div id="api-pill" class="pill off">MINING INIT...</div>
  </div>
  <div class="grid">
    <div class="panel">
      <div class="holo-box">
        <canvas id="holo-canvas" width="260" height="150"></canvas>
        <div style="font-size:11px;font-weight:700;color:var(--accent);letter-spacing:1.2px;margin-top:4px;">3D HOLO-CORE &bull; FANTASY AI</div>
      </div>
      <canvas id="neural-canvas" width="288" height="90" style="width:100%;height:90px;border-radius:8px;background:#06070a;border:1px solid rgba(168,85,247,0.38);"></canvas>
      <div class="stat-row"><span>Live Hashrate (10s)</span><b id="st-hr">--</b></div>
      <div class="stat-row"><span>Avg (60s / 15m)</span><b id="st-hr-avg">--</b></div>
      <div class="stat-row"><span>Peak Hashrate</span><b id="st-hr-max">--</b></div>
      <div class="stat-row"><span>CPU / CUDA</span><b id="st-backends">--</b></div>
      <div class="stat-row"><span>Algorithm</span><b id="st-algo">--</b></div>
      <div class="stat-row"><span>Pool / Diff</span><b id="st-pool">--</b></div>
      <div class="stat-row"><span>Shares (Acc / Rej)</span><b id="st-shares">0 / 0</b></div>
      <div class="stat-row"><span>Uptime / Ping</span><b id="st-uptime">--</b></div>
      <div class="quick-cmds">
        <button class="btn" onclick="sendKey('h')">[H] Hashrate</button>
        <button class="btn" onclick="sendKey('n')">[N] Neural</button>
        <button class="btn" onclick="sendKey('s')">[S] Shares</button>
        <button class="btn" onclick="sendKey('c')">[C] Conn</button>
        <button class="btn" onclick="sendKey('p')">[P] Pause</button>
        <button class="btn" onclick="sendKey('r')">[R] Resume</button>
      </div>
      <div style="border-top:1px solid rgba(0,229,255,0.25);padding-top:8px;display:flex;flex-direction:column;gap:6px;overflow-y:auto;">
        <div style="font-size:11.5px;font-weight:700;color:var(--purple);letter-spacing:1px;">MINER CONFIG (LIVE)</div>
        <input id="cfg-pool" placeholder="Pool (es. 127.0.0.1:6666)" style="background:#06070a;border:1px solid rgba(0,229,255,0.35);border-radius:5px;padding:5px 8px;color:#fff;font-family:'Share Tech Mono',monospace;font-size:12px;">
        <input id="cfg-wallet" placeholder="Wallet Address" style="background:#06070a;border:1px solid rgba(0,229,255,0.35);border-radius:5px;padding:5px 8px;color:#fff;font-family:'Share Tech Mono',monospace;font-size:11.5px;">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
          <input id="cfg-algo" list="algo-list" placeholder="Algorithm" style="background:#06070a;border:1px solid rgba(0,229,255,0.35);border-radius:5px;padding:5px 8px;color:#fff;font-family:'Share Tech Mono',monospace;font-size:12px;">
          <datalist id="algo-list">
            <option value="cn-heavy/xhv">
            <option value="rx/0">
            <option value="kawpow">
            <option value="ghostrider">
            <option value="verushash">
            <option value="sha256d">
          </datalist>
          <input id="cfg-worker" placeholder="Worker" style="background:#06070a;border:1px solid rgba(0,229,255,0.35);border-radius:5px;padding:5px 8px;color:#fff;font-family:'Share Tech Mono',monospace;font-size:12px;">
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11.5px;">
          <label>Threads (0=Auto): <input id="cfg-threads" type="number" min="0" max="256" style="width:58px;background:#06070a;border:1px solid rgba(0,229,255,0.35);border-radius:5px;padding:3px 6px;color:#fff;font-family:'Share Tech Mono',monospace;"></label>
          <label style="display:flex;align-items:center;gap:4px;"><input id="cfg-cuda" type="checkbox"> CUDA GPU</label>
        </div>
        <button class="btn" style="background:rgba(168,85,247,0.22);border-color:rgba(168,85,247,0.65);" onclick="saveConfig()">Save &amp; Restart Miner</button>
      </div>
    </div>
    <div class="panel">
      <div class="log-hdr">
        <span style="font-size:13px;font-weight:700;color:var(--accent);">FANTASY MINER &bull; LIVE NEURAL LOGS &amp; TELEMETRY</span>
        <div style="display:flex;gap:6px;">
          <button class="btn" onclick="scrollTopLogs()">Top</button>
          <button class="btn" onclick="scrollBotLogs()">Bottom</button>
        </div>
      </div>
      <div id="logs">Initializing FantasyMiner...</div>
    </div>
  </div>
</div>
<script>
const fmPath = new Path2D('M300,140 H720 V260 H440 V430 H660 V550 H440 V860 H300 Z');
function buildFlagTex(){
  const w=680, h=380, c=document.createElement('canvas'); c.width=w; c.height=h;
  const g=c.getContext('2d'), bg=g.createLinearGradient(0,0,w,h);
  bg.addColorStop(0,'#0e1726'); bg.addColorStop(1,'#05070e'); g.fillStyle=bg; g.fillRect(0,0,w,h);
  const splitTop=w*0.45, splitBot=w*0.30, cg=g.createLinearGradient(0,0,splitTop,h);
  cg.addColorStop(0,'#00e5ff'); cg.addColorStop(0.55,'#0ea5e9'); cg.addColorStop(1,'#a855f7'); g.fillStyle=cg;
  g.beginPath(); g.moveTo(0,0); g.lineTo(splitTop,0); g.lineTo(splitBot,h); g.lineTo(0,h); g.closePath(); g.fill();
  g.strokeStyle='rgba(255,255,255,0.6)'; g.lineWidth=3; g.beginPath(); g.moveTo(splitTop,0); g.lineTo(splitBot,h); g.stroke();
  g.save(); const sc=(h*0.60)/810; g.translate(w*0.18-500*sc, h*0.5-500*sc); g.scale(sc,sc); g.fillStyle='#fff'; g.fill(fmPath); g.restore();
  const leftSafe=w*0.44, maxTxtW=w*0.49; let fs=Math.round(h*0.20);
  g.save(); do { g.font='800 '+fs+'px Segoe UI,sans-serif'; if(g.measureText('FANTASY').width<=maxTxtW||fs<=18)break; fs-=2; } while(fs>18);
  const tx=leftSafe+6, ty=h*0.47;
  g.fillStyle='#00e5ff'; g.fillText('FANTASY',tx,ty);
  g.font='700 '+Math.round(h*0.105)+'px Consolas,monospace'; g.fillStyle='#a855f7'; g.fillText('MINER v5.0 ULTRA',tx,h*0.65); g.restore();
  return c;
}
const flagTex=buildFlagTex();
const bgC=document.getElementById('bg-canvas'), holoC=document.getElementById('holo-canvas'), neuC=document.getElementById('neural-canvas'), flagC=document.getElementById('flag-canvas');
let coins=[], W=0, H=0;
function resizeBg(){ W=bgC.width=window.innerWidth; H=bgC.height=window.innerHeight; coins=Array.from({length:22},(_,i)=>({x:Math.random()*W,y:Math.random()*H,s:0.7+Math.random(),r:10+Math.random()*8,sp:Math.random()*6.28,ssp:0.025,cyan:i%2===0})); }
resizeBg(); window.addEventListener('resize',resizeBg);
function frame(ts){
  const bctx=bgC.getContext('2d'); bctx.clearRect(0,0,W,H);
  coins.forEach(c=>{ c.y+=c.s; c.sp+=c.ssp; if(c.y-c.r>H){c.y=-20;c.x=Math.random()*W;} bctx.save(); bctx.translate(c.x,c.y); bctx.scale(Math.max(0.22,Math.abs(Math.cos(c.sp))),1); bctx.globalAlpha=0.25; bctx.beginPath(); for(let k=0;k<6;k++){const a=k*Math.PI/3; k?bctx.lineTo(Math.cos(a)*c.r,Math.sin(a)*c.r):bctx.moveTo(Math.cos(a)*c.r,Math.sin(a)*c.r);} bctx.closePath(); bctx.fillStyle='#05070e'; bctx.fill(); bctx.lineWidth=1.5; bctx.strokeStyle=c.cyan?'#00e5ff':'#a855f7'; bctx.stroke(); bctx.restore(); });
  const hctx=holoC.getContext('2d'), hw=holoC.width, hh=holoC.height, cx=hw/2, cy=hh/2, t=ts*0.0028; hctx.clearRect(0,0,hw,hh);
  const g=hctx.createRadialGradient(cx,cy,4,cx,cy,hh*0.48); g.addColorStop(0,'rgba(0,229,255,0.34)'); g.addColorStop(1,'rgba(6,7,11,0)'); hctx.fillStyle=g; hctx.fillRect(0,0,hw,hh);
  for(let r=0;r<3;r++){ hctx.save(); hctx.translate(cx,cy); hctx.rotate(t*(r%2?0.9:-0.7)+r*1.05); hctx.scale(1,0.38+0.12*Math.sin(t+r)); hctx.beginPath(); hctx.arc(0,0,hh*(0.24+r*0.08),0,Math.PI*2); hctx.strokeStyle=r===1?'rgba(168,85,247,0.85)':'rgba(0,229,255,0.85)'; hctx.lineWidth=2; hctx.stroke(); hctx.restore(); }
  hctx.save(); hctx.translate(cx,cy+Math.sin(t*1.6)*3); hctx.scale(Math.max(0.28,Math.abs(Math.cos(t*0.85))),1); const sc=(hh*0.46)/810; hctx.translate(-500*sc,-500*sc); hctx.scale(sc,sc); hctx.shadowColor='#00e5ff'; hctx.shadowBlur=16; hctx.fillStyle='#fff'; hctx.fill(fmPath); hctx.restore();
  const nctx=neuC.getContext('2d'), nw=neuC.width, nh=neuC.height; nctx.clearRect(0,0,nw,nh);
  const layers=[6,8,6,1], xs=[26,105,185,260], pts=[]; layers.forEach((cnt,li)=>{ pts[li]=[]; for(let i=0;i<cnt;i++) pts[li].push({x:xs[li], y:12+(i+0.5)*((nh-24)/cnt)}); });
  for(let li=0;li<layers.length-1;li++) pts[li].forEach((p,pi)=>pts[li+1].forEach((q,qi)=>{ nctx.strokeStyle='rgba(0,229,255,'+(0.12+0.25*(0.5+0.5*Math.sin(t*2+pi+qi))).toFixed(2)+')'; nctx.beginPath(); nctx.moveTo(p.x,p.y); nctx.lineTo(q.x,q.y); nctx.stroke(); }));
  pts.forEach((col,li)=>col.forEach((p,pi)=>{ nctx.beginPath(); nctx.arc(p.x,p.y,li===3?4:2.5,0,Math.PI*2); nctx.fillStyle=li===3?'#22c55e':(li===1?'#a855f7':'#00e5ff'); nctx.fill(); }));
  const fctx=flagC.getContext('2d'), cw=flagC.width, ch=flagC.height; fctx.clearRect(0,0,cw,ch); fctx.fillStyle='#00e5ff'; fctx.fillRect(4,4,3,ch-8);
  const slices=32, sw=flagTex.width/slices, fW=cw-12, fH=ch-14, dw=fW/slices;
  for(let s=0;s<slices;s++){ const u=s/slices, yOff=Math.sin(u*5.8-t*1.6)*3.8*Math.pow(u,0.85); fctx.drawImage(flagTex,s*sw,0,sw+0.6,flagTex.height,7+s*dw,7+yOff,dw+0.6,fH); }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
let autoScroll=true; const logEl=document.getElementById('logs');
logEl.addEventListener('scroll',()=>{ autoScroll=(logEl.scrollHeight-logEl.scrollTop-logEl.clientHeight)<30; });
function scrollTopLogs(){ autoScroll=false; logEl.scrollTop=0; }
function scrollBotLogs(){ autoScroll=true; logEl.scrollTop=logEl.scrollHeight; }
function sendKey(k){ fetch('/api/key',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k})}); }
async function loadConfig(){
  try{
    const r=await fetch('/api/config'); const c=await r.json();
    document.getElementById('cfg-pool').value=c.pool||'';
    document.getElementById('cfg-wallet').value=c.wallet||'';
    document.getElementById('cfg-algo').value=c.algo||'';
    document.getElementById('cfg-worker').value=c.worker||'';
    document.getElementById('cfg-threads').value=c.threads??0;
    document.getElementById('cfg-cuda').checked=!!c.cuda;
  }catch(e){}
}
async function saveConfig(){
  const body={
    pool:document.getElementById('cfg-pool').value.trim(),
    wallet:document.getElementById('cfg-wallet').value.trim(),
    algo:document.getElementById('cfg-algo').value.trim(),
    worker:document.getElementById('cfg-worker').value.trim(),
    threads:parseInt(document.getElementById('cfg-threads').value||'0',10)||0,
    cuda:document.getElementById('cfg-cuda').checked
  };
  await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
}
loadConfig();
function escHtml(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function ansiLineToHtml(raw){
  let out='', open=false; const re=/\x1b\[([0-9;]*)m/g; let last=0, m;
  while((m=re.exec(raw))!==null){ out+=escHtml(raw.slice(last,m.index)); last=re.lastIndex; const codes=m[1].split(';').map(Number); if(codes.includes(0)||m[1]===''){if(open){out+='</span>';open=false;}continue;} if(codes.includes(38)&&codes[codes.indexOf(38)+1]===2){const idx=codes.indexOf(38),r=codes[idx+2]||255,g=codes[idx+3]||255,b=codes[idx+4]||255;if(open)out+='</span>';out+=`<span style="color:rgb(${r},${g},${b});text-shadow:0 0 8px rgba(${r},${g},${b},0.45);font-weight:700;">`;open=true;} else if(codes.includes(97)){if(open)out+='</span>';out+='<span style="color:#ffffff;font-weight:700;text-shadow:0 0 6px rgba(255,255,255,0.35);">';open=true;} }
  out+=escHtml(raw.slice(last)); if(open) out+='</span>';
  out=out.replace(/(NEURAL AI|ResMLP-6-16-8-1|FANTASY)/g,'<span class="bn-ai">$1</span>');
  out=out.replace(/(accepted|new job|speed)/g,'<span class="bn-ok">$1</span>');
  out=out.replace(/\b(ERROR|rejected|error code)\b/g,'<span class="bn-err">$1</span>');
  const cls=/ERROR|rejected|error code/.test(raw)?'err':(/NEURAL|FANTASY|ResMLP/.test(raw)?'ai':(/accepted|new job/.test(raw)?'ok':''));
  return '<div class="log-row '+cls+'">'+(out||'&nbsp;')+'</div>';
}
function fmtHr(v){
  if(!v||v<=0) return '--';
  if(v>=1e6) return (v/1e6).toFixed(2)+' MH/s';
  if(v>=1e3) return (v/1e3).toFixed(2)+' kH/s';
  return v.toFixed(1)+' H/s';
}
function fmtUp(sec){
  sec=Math.max(0,sec|0);
  const h=Math.floor(sec/3600), m=Math.floor((sec%3600)/60), s=sec%60;
  return (h>0?h+'h ':'')+(m>0?m+'m ':'')+s+'s';
}
async function poll(){
  try{
    const r=await fetch('/api/state'); const j=await r.json();
    logEl.innerHTML=(j.logs||[]).map(ansiLineToHtml).join('');
    if(autoScroll) logEl.scrollTop=logEl.scrollHeight;
    const pill=document.getElementById('api-pill');
    const a=j.api||{};
    if(a.ok){
      pill.textContent=a.http_ok?'MINER ONLINE :16000':'MINER RUNNING (LOG)'; pill.className='pill';
      document.getElementById('st-hr').textContent=fmtHr(a.hashrate);
      document.getElementById('st-hr-avg').textContent=fmtHr(a.hr60s)+' / '+fmtHr(a.hr15m);
      document.getElementById('st-hr-max').textContent=fmtHr(a.hr_max);
      const cpuT=a.cpu_hr!=null?fmtHr(a.cpu_hr):(a.threads?a.threads+'T':'--');
      const gpuT=a.cuda_hr!=null?fmtHr(a.cuda_hr):'--';
      document.getElementById('st-backends').textContent=cpuT+' | '+gpuT;
      document.getElementById('st-algo').textContent=a.algo||'--';
      document.getElementById('st-pool').textContent=(a.pool||'--')+' ('+(a.diff||'--')+')';
      document.getElementById('st-shares').textContent=(a.accepted||0)+' / '+(a.rejected||0)+' ('+(a.total||0)+')';
      document.getElementById('st-uptime').textContent=fmtUp(a.uptime||0)+(a.latency_ms!=null?' • '+a.latency_ms+'ms':'');
    } else { pill.textContent='STARTING / STOPPED'; pill.className='pill off'; }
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
        if self.path == "/api/config":
            payload = json.dumps(load_gui_cfg()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload)
            return
        if self.path == "/api/state":
            with LOG_LOCK:
                logs = list(LOG_RING)[-300:]
            payload = json.dumps({"logs": logs, "api": query_miner_api()}).encode("utf-8")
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
        if self.path == "/api/config":
            ln = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(ln).decode("utf-8", errors="replace")
            try:
                data = json.loads(body)
            except Exception:
                data = {}
            cfg = save_gui_cfg(data)
            append_log(f"[FANTASY MINER CYBER GUI] Config saved -> pool={cfg['pool']} algo={cfg['algo']} threads={cfg['threads']} cuda={cfg['cuda']}")
            stop_miner()
            start_miner()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "config": cfg}).encode("utf-8"))
            return
        if self.path == "/api/key":
            ln = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(ln).decode("utf-8", errors="replace")
            try:
                k = json.loads(body).get("key", "")
            except Exception:
                k = ""
            ok = send_key(k)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": ok}).encode("utf-8"))
            return
        self.send_response(404)
        self.end_headers()


def open_cyber_window():
    import shutil
    import webbrowser
    time.sleep(0.5)
    app_dir = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "BLOCNERO", f"FantasyMinerApp_{PORT}")
    os.makedirs(app_dir, exist_ok=True)
    if os.name == "nt":
        edge = next((p for p in (
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            shutil.which("msedge.exe"),
        ) if p and os.path.exists(p)), None)
        if edge:
            t0 = time.time()
            edge_proc = subprocess.Popen([
                edge,
                f"--user-data-dir={app_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1280,820",
                f"--app=http://127.0.0.1:{PORT}/",
            ])
            edge_proc.wait()
            if time.time() - t0 >= 3.0:
                stop_miner()
                os._exit(0)
        else:
            webbrowser.open(f"http://127.0.0.1:{PORT}/")
    else:
        subprocess.Popen(["xdg-open", f"http://127.0.0.1:{PORT}/"])


class ExclusiveHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = False


def acquire_single_instance_mutex():
    if os.name != "nt":
        return None
    import ctypes
    k32 = ctypes.windll.kernel32
    handle = k32.CreateMutexW(None, False, "Local\\FantasyMinerCyberGUI_8075")
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


if __name__ == "__main__":
    _mutex = acquire_single_instance_mutex()
    if os.name == "nt" and _mutex is None:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{PORT}/")
        sys.exit(0)
    try:
        srv = ExclusiveHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{PORT}/")
        sys.exit(0)
    start_miner()
    threading.Thread(target=open_cyber_window, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_miner()
