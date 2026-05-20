"""
Garmin Intervals - Flask web app
Run locally:  python app.py
Deploy:       gunicorn app:app (see Procfile)
"""

import io
import os
import time
import threading
import uuid
from datetime import datetime

import garminconnect
from flask import Flask, jsonify, render_template, request, send_file, session

from export_excel import export_excel_bytes
from export_pdf import export_pdf_bytes
from extractor import get_splits_for_activity

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # HTTPS-only cookies on Railway (always HTTPS); plain HTTP in local dev
    SESSION_COOKIE_SECURE=bool(os.environ.get("RAILWAY_ENVIRONMENT")),
)

# ── Server-side session store ──────────────────────────────────────────────────
# UUID stored in the signed Flask cookie → live Garmin client in _sessions.
# Garmin client objects cannot be serialised, so we use a single-process model
# (--workers 1 --threads 4 in Procfile) with a shared in-memory dict protected
# by a lock for thread safety.
_sessions: dict = {}
_sessions_lock = threading.Lock()
_SESSION_TTL = 7200  # 2 hours

# ── Per-IP rate limiting ───────────────────────────────────────────────────────
# Sliding-window: max 20 API requests per 10-second window per IP.
_rate_buckets: dict = {}
_rate_lock = threading.Lock()
_RATE_MAX = 20
_RATE_WINDOW = 10  # seconds


def _allow_request(ip: str) -> bool:
    now = time.time()
    cutoff = now - _RATE_WINDOW
    with _rate_lock:
        bucket = _rate_buckets.get(ip, [])
        bucket = [t for t in bucket if t > cutoff]
        if len(bucket) >= _RATE_MAX:
            _rate_buckets[ip] = bucket
            return False
        bucket.append(now)
        _rate_buckets[ip] = bucket
    return True


@app.before_request
def check_rate_limit():
    if not request.path.startswith("/api/"):
        return
    ip = (
        request.headers.get("X-Forwarded-For", request.remote_addr or "")
        .split(",")[0]
        .strip()
    )
    if not _allow_request(ip):
        return jsonify({"ok": False, "error": "Troppe richieste. Rallenta e riprova."}), 429


def _cleanup_sessions() -> None:
    cutoff = time.time() - _SESSION_TTL
    with _sessions_lock:
        stale = [k for k, v in _sessions.items() if v["ts"] < cutoff]
        for k in stale:
            del _sessions[k]


def _get_entry() -> dict | None:
    """Return the session entry for the current request, refreshing its TTL."""
    sid = session.get("sid")
    if not sid:
        return None
    with _sessions_lock:
        entry = _sessions.get(sid)
        if entry:
            entry["ts"] = time.time()
        return entry


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/login", methods=["POST"])
def api_login():
    _cleanup_sessions()

    data     = request.get_json(force=True) or {}
    email    = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()
    mfa_code = (data.get("mfa_code") or "").strip()

    if not email or not password:
        return jsonify({"ok": False, "error": "Email e password obbligatori."}), 400

    def mfa_callback():
        return mfa_code

    try:
        client = garminconnect.Garmin(
            email=email,
            password=password,
            prompt_mfa=mfa_callback,
        )
        client.login()
    except garminconnect.GarminConnectAuthenticationError:
        return jsonify({"ok": False, "error": "Credenziali errate o codice MFA non valido."}), 401
    except garminconnect.GarminConnectTooManyRequestsError:
        return jsonify({"ok": False, "error": "Troppi tentativi. Attendi qualche minuto e riprova."}), 429
    except Exception as exc:
        return jsonify({"ok": False, "error": f"Errore di connessione: {exc}"}), 500

    sid = str(uuid.uuid4())
    with _sessions_lock:
        _sessions[sid] = {"client": client, "activities": {}, "ts": time.time()}
    session["sid"] = sid

    return jsonify({"ok": True})


@app.route("/api/activities")
def api_activities():
    entry = _get_entry()
    if not entry:
        return jsonify({"ok": False, "error": "Sessione scaduta. Effettua nuovamente il login."}), 401

    client = entry["client"]
    raw_n = request.args.get("n")
    try:
        n = int(raw_n) if raw_n is not None else 20
        if n < 1:
            n = 1
        if n > 200:
            n = 200
    except (ValueError, TypeError):
        return jsonify({"ok": False, "error": "Parametro n non valido."}), 400

    try:
        raw = client.get_activities(0, n)
    except Exception as exc:
        return jsonify({"ok": False, "error": f"Errore nel recupero attività: {exc}"}), 500

    activities = []
    for act in raw:
        start_raw = act.get("startTimeLocal", "")
        try:
            dt       = datetime.strptime(start_raw[:19], "%Y-%m-%dT%H:%M:%S")
            data_str = dt.strftime("%d/%m/%Y %H:%M")
        except Exception:
            data_str = start_raw or "Data sconosciuta"

        record = {
            "id":           act.get("activityId"),
            "nome":         act.get("activityName", "Attività senza nome"),
            "tipo":         (act.get("activityType") or {}).get("typeKey", "unknown"),
            "data":         data_str,
            "distanza_km":  round((act.get("distance") or 0) / 1000, 2),
            "durata_s":     act.get("duration") or 0,
        }
        activities.append(record)

    # Cache metadata so /api/export doesn't need to re-fetch the list
    sid = session.get("sid")
    with _sessions_lock:
        if sid in _sessions:
            _sessions[sid]["activities"] = {a["id"]: a for a in activities}

    return jsonify({"ok": True, "activities": activities})


@app.route("/api/export", methods=["POST"])
def api_export():
    entry = _get_entry()
    if not entry:
        return jsonify({"ok": False, "error": "Sessione scaduta. Effettua nuovamente il login."}), 401

    data         = request.get_json(force=True) or {}
    activity_ids = data.get("activity_ids", [])
    formato      = data.get("format", "pdf")

    if not activity_ids:
        return jsonify({"ok": False, "error": "Nessuna attività selezionata."}), 400

    client     = entry["client"]
    act_cache  = entry.get("activities", {})

    # Fetch splits only for the selected activities
    selected = []
    for aid in activity_ids:
        meta = act_cache.get(aid)
        if not meta:
            continue
        try:
            splits = get_splits_for_activity(client, aid, meta["nome"])
        except Exception as exc:
            splits = []
            app.logger.warning("Splits error for activity %s: %s", aid, exc)
        selected.append({**meta, "splits": splits})

    if not selected:
        return jsonify({"ok": False, "error": "Nessuna attività corrispondente trovata."}), 404

    try:
        if formato == "excel":
            buf      = export_excel_bytes(selected)
            filename = f"garmin_intervalli_{len(selected)}att.xlsx"
            mime     = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            buf      = export_pdf_bytes(selected)
            filename = f"garmin_intervalli_{len(selected)}att.pdf"
            mime     = "application/pdf"
    except Exception as exc:
        return jsonify({"ok": False, "error": f"Errore nella generazione del file: {exc}"}), 500

    return send_file(buf, mimetype=mime, as_attachment=True, download_name=filename)


@app.route("/api/logout", methods=["POST"])
def api_logout():
    sid = session.pop("sid", None)
    if sid:
        with _sessions_lock:
            _sessions.pop(sid, None)
    return jsonify({"ok": True})


# ── Dev server ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, host="0.0.0.0", port=port)
