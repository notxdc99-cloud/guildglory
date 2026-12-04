# new.py — Hosted Guild Joiner Web UI (Password-Only + Cinematic Dark UI)
# Run: pip install flask requests gunicorn
# Set env vars: WEB_PASS (default: axcpapa), SECRET_KEY (optional), PORT (optional)
import os
import json
import time
import threading
from datetime import datetime
from flask import Flask, request, session, redirect, url_for, render_template_string, flash
import requests

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "axcpapa-guild-joiner-secret")

# --- CONFIG ---
WEB_PASS = os.environ.get("WEB_PASS", "axcpapa")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(BASE_DIR, "accounts.json")
API_URL = "https://ngsujeetguild-manejar.vercel.app/Join"
DELAY = 2

# --- LOG & JOB STATE (in-memory) ---
log_lines = []
log_lock = threading.Lock()
job_running = False
job_lock = threading.Lock()


def log(msg, status="INFO"):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] [{status}] {msg}"
    with log_lock:
        log_lines.append(line)
        if len(log_lines) > 500:
            log_lines.pop(0)
    print(line)


# --- CORE JOIN LOGIC ---
def load_accounts():
    log(f"Looking for accounts at: {ACCOUNTS_FILE}", "INFO")

    if not os.path.exists(ACCOUNTS_FILE):
        log(f"accounts.json NOT FOUND at {ACCOUNTS_FILE}", "ERROR")
        log(f"Current working directory: {os.getcwd()}", "ERROR")
        try:
            log(f"Files in script dir: {os.listdir(BASE_DIR)}", "ERROR")
        except Exception as e:
            log(f"Could not list dir: {e}", "ERROR")
        return []

    try:
        with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            raw = f.read()
        log(f"accounts.json size: {len(raw)} bytes", "INFO")

        if not raw.strip():
            log("accounts.json is EMPTY", "ERROR")
            return []

        accounts = json.loads(raw)

        if not isinstance(accounts, list):
            log(f"accounts.json root is {type(accounts).__name__}, expected list", "ERROR")
            return []

        log(f"Total entries in file: {len(accounts)}", "INFO")

        valid = []
        for i, a in enumerate(accounts):
            if not isinstance(a, dict):
                log(f"  [{i}] not a dict — skipped", "WARNING")
                continue
            uid = a.get("uid")
            pw = a.get("password")
            if not uid or not pw:
                log(f"  [{i}] missing uid/password — skipped", "WARNING")
                continue
            valid.append({"uid": str(uid), "password": str(pw)})

        log(f"Valid accounts loaded: {len(valid)}", "INFO")
        return valid

    except json.JSONDecodeError as e:
        log(f"JSON PARSE ERROR: {e}", "ERROR")
        return []
    except Exception as e:
        log(f"File Error: {e}", "ERROR")
        return []


def join_guild(guild_uid, account):
    uid = str(account["uid"])
    password = str(account["password"])
    params = {"guild_uid": guild_uid, "uid": uid, "password": password}
    try:
        r = requests.get(API_URL, params=params, timeout=20)
        try:
            data = r.json()
        except ValueError:
            data = {"response": r.text}
        log(f"Account UID: {uid} | HTTP {r.status_code}", "INFO")
        if r.ok and isinstance(data, dict):
            result = data.get("data", data)
            if result.get("success") is True:
                log(f"{uid} Guild Request Successful!", "SUCCESS")
                return True
            else:
                log(f"{uid} Request Failed: {result}", "ERROR")
        else:
            log(f"API Error: {data}", "ERROR")
    except requests.Timeout:
        log(f"{uid} Request Timeout!", "ERROR")
    except requests.RequestException as e:
        log(f"{uid} Network Error: {e}", "ERROR")
    except Exception as e:
        log(f"Unexpected Error: {e}", "ERROR")
    return False


def run_join(guild_uid, limit):
    global job_running
    with job_lock:
        job_running = True
    try:
        accounts = load_accounts()
        if not accounts:
            log("No valid accounts found!", "ERROR")
            return
        accounts = accounts[:limit]
        log(f"Starting join for Guild {guild_uid} with {len(accounts)} accounts", "INFO")
        success = 0
        fail = 0
        for i, acc in enumerate(accounts, 1):
            log(f"[{i}/{len(accounts)}] Processing {acc['uid']}", "INFO")
            if join_guild(guild_uid, acc):
                success += 1
            else:
                fail += 1
            if i < len(accounts):
                time.sleep(DELAY)
        log(f"FINISHED — Success: {success}, Failed: {fail}", "SUCCESS")
    finally:
        with job_lock:
            job_running = False


# --- SHARED STYLES ---
BASE_STYLES = """
:root {
  --bg: #050505;
  --surface: #0b0c0f;
  --surface-2: #111318;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.16);
  --text: #f5f7fa;
  --muted: #8a92a2;
  --accent: #38bdf8;
  --accent-glow: rgba(56, 189, 248, 0.18);
  --ok: #22c55e;
  --err: #ef4444;
  --warn: #f59e0b;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  min-height: 100vh;
  background:
    radial-gradient(ellipse 80% 45% at 50% -10%, rgba(56, 189, 248, 0.12), transparent 65%),
    var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  letter-spacing: -0.015em;
  line-height: 1.5;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  border: 1px solid var(--border-strong);
  background: var(--text);
  color: #050505;
  font-weight: 600;
  font-size: 0.9rem;
  padding: 0.7rem 1.2rem;
  border-radius: 10px;
  cursor: pointer;
  text-decoration: none;
  transition: transform 0.15s ease, opacity 0.15s ease, background 0.15s ease;
}

.btn:hover { opacity: 0.92; transform: translateY(-1px); }
.btn:active { transform: translateY(0); }

.btn-ghost {
  background: rgba(255, 255, 255, 0.04);
  color: var(--text);
  border-color: var(--border);
  font-weight: 500;
}

.btn-ghost:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: var(--border-strong);
}

.flash-list {
  margin: 1rem 0 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 0.5rem;
}

.flash-item {
  font-size: 0.85rem;
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.35);
  color: #fca5a5;
}
"""

LOGIN_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Access — Guild Joiner</title>
  <style>
    """ + BASE_STYLES + """
    .auth-wrap {
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 1.5rem;
    }
    .auth-card {
      width: 100%;
      max-width: 400px;
      background: linear-gradient(180deg, rgba(17, 19, 24, 0.92), rgba(11, 12, 15, 0.96));
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 2rem;
      box-shadow: 0 24px 70px rgba(0, 0, 0, 0.65);
    }
    .eyebrow {
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: var(--accent);
      font-weight: 600;
      margin-bottom: 0.5rem;
    }
    h1 {
      margin: 0 0 0.4rem;
      font-size: 1.75rem;
      letter-spacing: -0.03em;
      line-height: 1.15;
    }
    .sub {
      margin: 0 0 1.5rem;
      color: var(--muted);
      font-size: 0.9rem;
    }
    label {
      display: block;
      font-size: 0.8rem;
      color: var(--muted);
      margin-bottom: 0.45rem;
    }
    input[type="password"] {
      width: 100%;
      padding: 0.78rem 0.9rem;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 0.95rem;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }
    input[type="password"]:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px var(--accent-glow);
    }
    .auth-btn {
      width: 100%;
      margin-top: 1rem;
      padding: 0.82rem 1rem;
    }
  </style>
</head>
<body>
  <main class="auth-wrap">
    <section class="auth-card">
      <div class="eyebrow">Control Console</div>
      <h1>Guild Joiner</h1>
      <p class="sub">Enter access passkey to unlock operations.</p>
      <form method="post" autocomplete="off">
        <label for="pass">Access Pass</label>
        <input id="pass" name="password" type="password" placeholder="Enter pass" required autofocus>
        <button class="btn auth-btn" type="submit">Unlock Console</button>
      </form>
      {% with msgs = get_flashed_messages() %}
        {% if msgs %}
          <ul class="flash-list">
            {% for m in msgs %}<li class="flash-item">{{ m }}</li>{% endfor %}
          </ul>
        {% endif %}
      {% endwith %}
    </section>
  </main>
</body>
</html>
"""

DASH_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Guild Joiner — Control Panel</title>
  <style>
    """ + BASE_STYLES + """
    .topbar {
      position: sticky;
      top: 0;
      z-index: 10;
      backdrop-filter: blur(14px);
      background: rgba(5, 5, 5, 0.78);
      border-bottom: 1px solid var(--border);
    }
    .topbar-inner {
      max-width: 1040px;
      margin: 0 auto;
      padding: 0.95rem 1.5rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 0.7rem;
      font-weight: 700;
      font-size: 1rem;
      letter-spacing: -0.02em;
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: var(--ok);
      box-shadow: 0 0 12px var(--ok);
    }
    .container {
      max-width: 1040px;
      margin: 0 auto;
      padding: 2rem 1.5rem 3rem;
      display: grid;
      gap: 1.5rem;
    }
    .hero-head {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 1rem;
    }
    .eyebrow {
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: var(--accent);
      font-weight: 600;
      margin-bottom: 0.35rem;
    }
    h1 {
      margin: 0;
      font-size: clamp(1.75rem, 3.5vw, 2.5rem);
      letter-spacing: -0.035em;
      line-height: 1.08;
    }
    .stats-row {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 0.9rem;
    }
    @media (max-width: 680px) {
      .stats-row { grid-template-columns: 1fr; }
    }
    .stat-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1rem 1.15rem;
    }
    .stat-label {
      font-size: 0.75rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }
    .stat-val {
      margin-top: 0.3rem;
      font-size: 1.15rem;
      font-weight: 600;
      word-break: break-all;
    }
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.35rem;
    }
    .panel-title {
      margin: 0 0 1rem;
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--text);
    }
    .run-form {
      display: grid;
      grid-template-columns: 1.4fr 0.8fr auto;
      gap: 0.9rem;
      align-items: end;
    }
    @media (max-width: 720px) {
      .run-form { grid-template-columns: 1fr; }
    }
    .field label {
      display: block;
      font-size: 0.78rem;
      color: var(--muted);
      margin-bottom: 0.4rem;
    }
    .field input {
      width: 100%;
      padding: 0.74rem 0.9rem;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 0.95rem;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }
    .field input:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px var(--accent-glow);
    }
    .log-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      margin-bottom: 0.85rem;
      flex-wrap: wrap;
    }
    .log-actions {
      display: flex;
      gap: 0.5rem;
    }
    .btn-sm {
      padding: 0.45rem 0.75rem;
      font-size: 0.8rem;
      border-radius: 8px;
    }
    pre#logbox {
      margin: 0;
      background: #030406;
      color: #d6dde8;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.1rem;
      height: 390px;
      overflow: auto;
      font-size: 0.82rem;
      line-height: 1.55;
      white-space: pre-wrap;
      word-break: break-word;
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="dot" aria-hidden="true"></span>
        <span>GUILD JOINER</span>
      </div>
      <a class="btn btn-ghost btn-sm" href="/logout">Lock</a>
    </div>
  </header>

  <main class="container">
    <div class="hero-head">
      <div>
        <div class="eyebrow">Dispatch Pipeline</div>
        <h1>Operations Control</h1>
      </div>
    </div>

    {% with msgs = get_flashed_messages() %}
      {% if msgs %}
        <ul class="flash-list" style="margin-top:0;">
          {% for m in msgs %}<li class="flash-item">{{ m }}</li>{% endfor %}
        </ul>
      {% endif %}
    {% endwith %}

    <section class="stats-row">
      <div class="stat-card">
        <div class="stat-label">Worker State</div>
        <div class="stat-val mono" id="worker-state">{{ "ACTIVE" if running else "STANDBY" }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Step Delay</div>
        <div class="stat-val mono">{{ delay }}s / request</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Accounts Source</div>
        <div class="stat-val mono">accounts.json</div>
      </div>
    </section>

    <section class="panel">
      <h2 class="panel-title">Launch Batch</h2>
      <form class="run-form" method="post" action="/start">
        <div class="field">
          <label for="guild_id">Guild ID</label>
          <input id="guild_id" name="guild_id" class="mono" placeholder="e.g. 12345678" required pattern="[0-9]+">
        </div>
        <div class="field">
          <label for="limit">Account Limit</label>
          <input id="limit" name="limit" type="number" min="1" value="5" class="mono" required>
        </div>
        <button class="btn" type="submit">Start Join</button>
      </form>
    </section>

    <section class="panel">
      <div class="log-header">
        <h2 class="panel-title" style="margin:0;">Live Execution Stream</h2>
        <div class="log-actions">
          <button class="btn btn-ghost btn-sm" type="button" id="copy-btn">Copy Logs</button>
          <button class="btn btn-ghost btn-sm" type="button" id="clear-btn">Clear View</button>
        </div>
      </div>
      <pre id="logbox" class="mono">{{ logs }}</pre>
    </section>
  </main>

  <script>
    const logbox = document.getElementById('logbox');
    const workerState = document.getElementById('worker-state');
    const copyBtn = document.getElementById('copy-btn');
    const clearBtn = document.getElementById('clear-btn');

    function syncLogs() {
      fetch('/logs')
        .then(r => {
          if (!r.ok) return null;
          return r.json();
        })
        .then(data => {
          if (!data) return;
          const nearBottom = logbox.scrollTop + logbox.clientHeight >= logbox.scrollHeight - 40;
          logbox.textContent = data.logs;
          workerState.textContent = data.running ? 'ACTIVE' : 'STANDBY';
          if (nearBottom) {
            logbox.scrollTop = logbox.scrollHeight;
          }
        })
        .catch(() => {});
    }

    copyBtn.addEventListener('click', () => {
      navigator.clipboard?.writeText(logbox.textContent || '');
      copyBtn.textContent = 'Copied';
      setTimeout(() => { copyBtn.textContent = 'Copy Logs'; }, 1200);
    });

    clearBtn.addEventListener('click', () => {
      logbox.textContent = '';
    });

    logbox.scrollTop = logbox.scrollHeight;
    setInterval(syncLogs, 2000);
  </script>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        if request.form.get("password") == WEB_PASS:
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Invalid access pass")
    return render_template_string(LOGIN_TEMPLATE)


@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    with log_lock:
        logs = "\n".join(log_lines[-100:])
    with job_lock:
        running = job_running
    return render_template_string(DASH_TEMPLATE, logs=logs, running=running, delay=DELAY)


@app.route("/start", methods=["POST"])
def start():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    guild_id = request.form.get("guild_id", "").strip()
    limit = request.form.get("limit", type=int) or 5
    if not guild_id.isdigit():
        flash("Invalid Guild ID — digits only.")
        return redirect(url_for("dashboard"))
    if limit < 1:
        limit = 1
    threading.Thread(target=run_join, args=(guild_id, limit), daemon=True).start()
    flash(f"Started join for Guild {guild_id} with up to {limit} accounts.")
    return redirect(url_for("dashboard"))


@app.route("/logs")
def logs():
    if not session.get("logged_in"):
        return "Unauthorized", 401
    with log_lock:
        recent = "\n".join(log_lines[-200:])
    with job_lock:
        running = job_running
    return {"logs": recent, "running": running}


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 25086))
    log(f"Web UI starting on 0.0.0.0:{port}")
    log(f"Script dir: {BASE_DIR}")
    log(f"Accounts file will be read from: {ACCOUNTS_FILE}")
    app.run(host="0.0.0.0", port=port, debug=False)
