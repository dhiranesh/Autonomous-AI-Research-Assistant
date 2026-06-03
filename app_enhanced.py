import os
import sqlite3
import json
from datetime import datetime
from pathlib import Path
import re
import time

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    send_from_directory,
)
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

import PyPDF2
import requests

# --- Configuration ---
BASE_DIR = Path(__file__).parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
DB_PATH = BASE_DIR / "data.db"
ALLOWED_EXTENSIONS = {"pdf"}
SECRET_KEY = os.environ.get("FLASK_SECRET", "dev-secret")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max file size
app.secret_key = SECRET_KEY

# --- Ollama Configuration (Local AI) ---
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "mistral"

def check_ollama():
    """Check if Ollama is running."""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        return resp.status_code == 200
    except:
        return False

OLLAMA_AVAILABLE = check_ollama()
print(f"Ollama available: {OLLAMA_AVAILABLE}")

def extract_sentences(text, count=3):
    """Extract sentences using regex."""
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]
    return " ".join(sentences[:count])

def extract_paragraphs(text, count=2):
    """Extract paragraphs using regex."""
    paragraphs = re.split(r'\n\n+', text)
    paragraphs = [p.strip() for p in paragraphs if len(p.strip()) > 30]
    return "\n\n".join(paragraphs[:count])

def call_ollama(prompt, max_tokens=400):
    """Call Ollama API for text generation."""
    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "num_predict": max_tokens,
        }
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json=payload,
            timeout=120,
        )
        if response.status_code == 200:
            data = response.json()
            return data.get("response", "").strip()
        else:
            return None
    except:
        return None

def simple_summarize(text):
    """Generate summary using Ollama or regex fallback."""
    chunk = text[:2000]
    
    # Try Ollama first
    if OLLAMA_AVAILABLE:
        prompt = f"Summarize this in 3 sentences:\n\n{chunk}\n\nSummary:"
        result = call_ollama(prompt, max_tokens=200)
        if result and len(result) > 10:
            return result
    
    # Fallback: Extract key sentences
    return extract_sentences(chunk, 3)

def simple_qa(question, context):
    """Answer a question using Ollama or fallback."""
    # Try Ollama first
    if OLLAMA_AVAILABLE:
        prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"
        result = call_ollama(prompt, max_tokens=300)
        if result and len(result) > 5:
            return result
    
    # Fallback: Search for relevant sentences from context
    keywords = question.split()[:3]
    pattern = '|'.join(re.escape(kw) for kw in keywords if len(kw) > 3)
    if pattern:
        matches = re.findall(f'[^.!?]*(?:{pattern})[^.!?]*[.!?]', context, re.IGNORECASE)
        if matches:
            return " ".join(matches[:2])
    
    return extract_sentences(context, 2)

def extract_key_points(text):
    """Extract key points using Ollama or regex."""
    chunk = text[:1500]
    
    # Try Ollama first
    if OLLAMA_AVAILABLE:
        prompt = f"List 5 key points from this text:\n\n{chunk}\n\nKey points:"
        result = call_ollama(prompt, max_tokens=250)
        if result:
            return result
    
    # Fallback: Extract first 5 paragraphs and split into points
    paras = extract_paragraphs(chunk, 5)
    lines = [l.strip() for l in paras.split('\n') if len(l.strip()) > 20]
    return "\n".join(lines[:5])

print("AI backend ready (Ollama if available, regex fallback enabled).")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password_hash TEXT
    )
    """
    )
    cur.execute(
        """
    CREATE TABLE IF NOT EXISTS papers (
        id INTEGER PRIMARY KEY,
        filename TEXT,
        filepath TEXT,
        text TEXT,
        uploaded_by TEXT,
        created_at TEXT
    )
    """
    )
    cur.execute(
        """
    CREATE TABLE IF NOT EXISTS chats (
        id INTEGER PRIMARY KEY,
        username TEXT,
        paper_id INTEGER,
        question TEXT,
        answer TEXT,
        ts TEXT
    )
    """
    )
    # Create a demo user if none
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ("admin", generate_password_hash("password")),
        )
    conn.commit()
    conn.close()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(path):
    text = []
    try:
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text)
    except Exception as e:
        print("PDF extraction error:", e)
    return "\n".join(text)


@app.route("/static/<path:filename>")
def static_proxy(filename):
    return send_from_directory(str(BASE_DIR / "static"), filename)


@app.route("/")
def index():
    if session.get("username"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"]) 
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        conn.close()
        if row and check_password_hash(row[0], password):
            session["username"] = username
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Invalid credentials")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, filename, created_at, uploaded_by FROM papers ORDER BY id DESC")
    papers = [dict(id=r[0], filename=r[1], created_at=r[2], uploaded_by=r[3]) for r in cur.fetchall()]
    conn.close()
    return render_template("dashboard.html", papers=papers, username=session.get("username"))


@app.route("/upload", methods=["POST"])
def upload():
    if not session.get("username"):
        return jsonify({"error": "unauthorized"}), 403
    if "file" not in request.files:
        return jsonify({"error": "no file"}), 400
    file = request.files["file"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "invalid file"}), 400
    filename = secure_filename(file.filename)
    dest = UPLOAD_FOLDER / f"{datetime.utcnow().timestamp()}_{filename}"
    file.save(dest)
    text = extract_text_from_pdf(dest)
    if not text:
        os.remove(dest)
        return jsonify({"error": "failed to extract text from PDF"}), 400
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO papers (filename, filepath, text, uploaded_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (filename, str(dest), text, session.get("username"), datetime.utcnow().isoformat()),
    )
    conn.commit()
    paper_id = cur.lastrowid
    conn.close()
    return jsonify({"success": True, "id": paper_id})


@app.route("/paper/<int:paper_id>")
def get_paper(paper_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, filename, text, uploaded_by, created_at FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify({"id": row[0], "filename": row[1], "text": row[2], "uploaded_by": row[3], "created_at": row[4]})


@app.route("/delete/<int:paper_id>", methods=["DELETE"])
def delete(paper_id):
    if not session.get("username"):
        return jsonify({"error": "unauthorized"}), 403
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT filepath FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "not found"}), 404
    try:
        os.remove(row[0])
    except:
        pass
    cur.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
    cur.execute("DELETE FROM chats WHERE paper_id = ?", (paper_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.route("/summarize/<int:paper_id>", methods=["POST"])
def summarize(paper_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT text FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "paper not found"}), 404
    text = row[0]
    summary = simple_summarize(text)
    key_points = extract_key_points(text)
    kp_list = [s.strip() for s in key_points.split("\n") if s.strip()][:8]
    return jsonify({"summary": summary, "key_points": kp_list})


@app.route("/ask/<int:paper_id>", methods=["POST"])
def ask(paper_id):
    data = request.json or {}
    question = data.get("question", "").strip()
    username = session.get("username", "anonymous")
    if not question:
        return jsonify({"error": "no question"}), 400
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT text FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "paper not found"}), 404
    text = row[0]
    context = text[:1500]
    answer = simple_qa(question, context)
    cur.execute(
        "INSERT INTO chats (username, paper_id, question, answer, ts) VALUES (?, ?, ?, ?, ?)",
        (username, paper_id, question, answer, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()
    return jsonify({"answer": answer})


@app.route("/chats/<int:paper_id>")
def get_chats(paper_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, username, question, answer, ts FROM chats WHERE paper_id = ? ORDER BY id DESC LIMIT 200",
        (paper_id,),
    )
    rows = cur.fetchall()
    conn.close()
    chats = [dict(id=r[0], username=r[1], question=r[2], answer=r[3], ts=r[4]) for r in rows]
    return jsonify(chats)


@app.route("/search", methods=["GET"])
def search():
    if not session.get("username"):
        return jsonify({"error": "unauthorized"}), 403
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, filename, created_at FROM papers WHERE filename LIKE ? ORDER BY id DESC",
        (f"%{q}%",),
    )
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(id=r[0], filename=r[1], created_at=r[2]) for r in rows])


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
