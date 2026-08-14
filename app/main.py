import json, os, re, sqlite3, subprocess, uuid
from pathlib import Path
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, url_for

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "consultbae.db"
UPLOADS = ROOT / "uploads"
UPLOADS.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def norm(v):
    return re.sub(r"\s+", " ", (v or "").strip().lower())

def phone_norm(v):
    d = re.sub(r"\D", "", v or "")
    return d[-10:] if len(d) >= 10 else d

def audio_probe(path):
    cmd = [
        "ffprobe","-v","error","-show_entries",
        "format=duration,bit_rate:stream=sample_rate,bit_rate",
        "-of","json",str(path)
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(p.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    audio = next((s for s in streams if s.get("sample_rate")), streams[0] if streams else {})
    duration = float(fmt.get("duration") or 0)
    sample_rate = float(audio.get("sample_rate") or 0) / 1000
    bitrate = float(audio.get("bit_rate") or fmt.get("bit_rate") or 0) / 1000

    # EBU R128 integrated loudness; fallback to mean volume.
    loudness = None
    cmd2 = ["ffmpeg","-hide_banner","-i",str(path),"-af","ebur128=framelog=verbose","-f","null","-"]
    p2 = subprocess.run(cmd2, capture_output=True, text=True)
    matches = re.findall(r"I:\s*(-?\d+(?:\.\d+)?) LUFS", p2.stderr)
    if matches:
        loudness = float(matches[-1])
    if loudness is None:
        cmd3 = ["ffmpeg","-hide_banner","-i",str(path),"-af","volumedetect","-f","null","-"]
        p3 = subprocess.run(cmd3, capture_output=True, text=True)
        m = re.findall(r"mean_volume:\s*(-?\d+(?:\.\d+)?) dB", p3.stderr)
        if m:
            loudness = float(m[-1])
    return duration, sample_rate, bitrate, loudness

def get_or_create_person(name, phone):
    n = norm(name)
    p = phone_norm(phone)
    c = db()
    row = c.execute("SELECT * FROM people WHERE normalized_phone=? LIMIT 1", (p,)).fetchone() if p else None
    if not row and n:
        row = c.execute("SELECT * FROM people WHERE normalized_name=? LIMIT 1", (n,)).fetchone()
    if row:
        c.close()
        return row["id"]
    cur = c.execute(
        "INSERT INTO people(name,normalized_name,phone,normalized_phone) VALUES(?,?,?,?)",
        (name, n, phone, p)
    )
    c.commit()
    pid = cur.lastrowid
    c.close()
    return pid

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/")
def index():
    return render_template("index.html")

@app.post("/submit")
def submit():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    audio = request.files.get("audio")
    if not name or not phone or not audio or not audio.filename:
        return "Name, phone and audio are required.", 400
    suffix = Path(audio.filename).suffix.lower() or ".bin"
    stored = f"{uuid.uuid4().hex}{suffix}"
    target = UPLOADS / stored
    audio.save(target)
    try:
        duration, sr, bitrate, loudness = audio_probe(target)
    except Exception as e:
        target.unlink(missing_ok=True)
        return f"Audio processing failed: {e}", 400

    pid = get_or_create_person(name, phone)
    c = db()
    c.execute(
        """INSERT INTO audio_submissions
           (person_id,original_filename,stored_filename,duration_seconds,sample_rate_khz,bitrate_kbps,loudness_db)
           VALUES(?,?,?,?,?,?,?)""",
        (pid, audio.filename, stored, duration, sr, bitrate, loudness)
    )
    c.commit()
    c.close()
    return redirect(url_for("submissions"))

@app.get("/submissions")
def submissions():
    c = db()
    rows = c.execute("""
        SELECT a.*, p.name, p.phone
        FROM audio_submissions a JOIN people p ON p.id=a.person_id
        ORDER BY a.created_at DESC
    """).fetchall()
    c.close()
    return render_template("submissions.html", rows=rows)

@app.get("/uploads/<path:filename>")
def uploaded(filename):
    return send_from_directory(UPLOADS, filename, as_attachment=False)

@app.post("/api/check-duplicate")
def check_duplicate():
    payload = request.get_json(silent=True) or {}
    name = payload.get("name", "")
    phone = phone_norm(payload.get("phone", ""))
    email = norm(payload.get("email", ""))
    c = db()
    conditions, args = [], []
    if phone:
        conditions.append("normalized_phone=?")
        args.append(phone)
    if email:
        conditions.append("normalized_email=?")
        args.append(email)
    if name:
        conditions.append("normalized_name=?")
        args.append(norm(name))
    row = None
    if conditions:
        row = c.execute(
            "SELECT id,name,phone,email FROM people WHERE " + " OR ".join(conditions) + " LIMIT 1", args
        ).fetchone()
    c.close()
    return jsonify({
        "duplicate": bool(row),
        "person": dict(row) if row else None
    })

if __name__ == "__main__":
    app.run(debug=True)
