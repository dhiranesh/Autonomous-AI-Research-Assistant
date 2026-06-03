import os
import sqlite3
import json
import base64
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
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}
SECRET_KEY = os.environ.get("FLASK_SECRET", "dev-secret")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max file size
app.secret_key = SECRET_KEY

# --- Nvidia Stepfun Configuration ---
NVIDIA_API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY", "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")
STEPFUN_MODEL = "stepfun-ai/step-3.7-flash"

IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

def is_image_file(filename):
    ext = Path(filename).suffix.lower()
    return ext in IMAGE_MIME_TYPES

def read_image_data_url(path):
    ext = Path(path).suffix.lower()
    mime = IMAGE_MIME_TYPES.get(ext, "image/jpeg")
    with open(path, "rb") as f:
        image_b64 = base64.b64encode(f.read()).decode()
    return f"data:{mime};base64,{image_b64}"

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

def call_stepfun(messages, max_tokens=1500):
    """Call Stepfun API on Nvidia NIM for completions."""
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    payload = {
        "model": STEPFUN_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "top_p": 0.95,
        "stream": False,
    }
    try:
        response = requests.post(NVIDIA_API_URL, headers=headers, json=payload, timeout=60)
        if response.status_code == 200:
            res_json = response.json()
            if "choices" in res_json and res_json["choices"]:
                msg = res_json["choices"][0]["message"]
                content = msg.get("content")
                if content:
                    return content.strip()
                # Fallback to reasoning if content is not populated yet
                reasoning = msg.get("reasoning_content") or msg.get("reasoning")
                if reasoning:
                    return reasoning.strip()
        else:
            print(f"Stepfun API error status: {response.status_code}, response: {response.text}")
    except Exception as e:
        print("Stepfun API exception:", e)
    return None

def simple_summarize(text, filepath=None):
    """Generate summary using Stepfun multimodal model or fallback."""
    if filepath and is_image_file(filepath):
        try:
            data_url = read_image_data_url(filepath)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Provide a clear, detailed summary of this image in markdown format, explaining its main content, any charts or text present, and its key takeaways in 3 to 5 sentences."},
                        {"type": "image_url", "image_url": {"url": data_url}}
                    ]
                }
            ]
            res = call_stepfun(messages, max_tokens=1000)
            if res:
                return res
        except Exception as e:
            print("Summarize image error:", e)
    
    # PDF text fallback
    prompt = (
        "You are an expert research assistant. Please summarize the following text in 3-5 clear sentences using markdown format:\n\n"
        f"{text[:15000]}\n\n"
        "Summary:"
    )
    messages = [{"role": "user", "content": prompt}]
    res = call_stepfun(messages, max_tokens=1000)
    if res:
        return res
    return extract_sentences(text, 3)

def simple_qa(question, context, filepath=None):
    """Answer a question using Stepfun or fallback."""
    if filepath and is_image_file(filepath):
        try:
            data_url = read_image_data_url(filepath)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Question: {question}\n\nAnswer the question directly and accurately based on the contents of the image using markdown format. Use bullet points or tables where appropriate."},
                        {"type": "image_url", "image_url": {"url": data_url}}
                    ]
                }
            ]
            res = call_stepfun(messages, max_tokens=1500)
            if res:
                return res
        except Exception as e:
            print("QA image error:", e)
            
    prompt = (
        "You are a helpful research assistant. Answer the user's question directly, clearly, and concisely in markdown format based on the following context. If you cannot find the answer in the context, use your general knowledge but state clearly that it is not in the context. Use formatting like bullet points, tables, and bold text to present the information beautifully.\n\n"
        f"Context:\n{context[:20000]}\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )
    messages = [{"role": "user", "content": prompt}]
    res = call_stepfun(messages, max_tokens=1500)
    if res:
        return res
        
    # Fallback: search keywords
    keywords = question.split()[:3]
    pattern = '|'.join(re.escape(kw) for kw in keywords if len(kw) > 3)
    if pattern:
        matches = re.findall(f'[^.!?]*(?:{pattern})[^.!?]*[.!?]', context, re.IGNORECASE)
        if matches:
            return " ".join(matches[:2])
    return extract_sentences(context, 2)

def extract_key_points(text, filepath=None):
    """Extract key points using Stepfun multimodal model or fallback."""
    if filepath and is_image_file(filepath):
        try:
            data_url = read_image_data_url(filepath)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "List 5 key points or main takeaways from this image using markdown bullet points."},
                        {"type": "image_url", "image_url": {"url": data_url}}
                    ]
                }
            ]
            res = call_stepfun(messages, max_tokens=1000)
            if res:
                return res
        except Exception as e:
            print("Key points image error:", e)
            
    prompt = (
        "You are an expert research assistant. Please extract 5 key points or takeaways from the following text using markdown bullet points:\n\n"
        f"{text[:15000]}\n\n"
        "Key points:"
    )
    messages = [{"role": "user", "content": prompt}]
    res = call_stepfun(messages, max_tokens=1000)
    if res:
        return res
    
    paras = extract_paragraphs(text, 5)
    lines = [l.strip() for l in paras.split('\n') if len(l.strip()) > 20]
    return "\n".join(f"- {l}" for l in lines[:5])

print("AI backend ready (NVIDIA NIM Stepfun integrated).")


def build_research_brief(paper_row, chat_rows):
    """Build a markdown research brief from paper data and recent chats."""
    paper_id, filename, text, uploaded_by, created_at, filepath = paper_row
    summary = simple_summarize(text, filepath)
    key_points = [s.strip("- ").strip() for s in extract_key_points(text, filepath).split("\n") if s.strip()][:8]

    lines = []
    lines.append(f"# Research Brief: {filename}")
    lines.append("")
    lines.append(f"- Paper ID: {paper_id}")
    lines.append(f"- Uploaded By: {uploaded_by}")
    lines.append(f"- Uploaded At: {created_at}")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append(summary or "No summary available.")
    lines.append("")
    lines.append("## Key Points")
    if key_points:
        for point in key_points:
            lines.append(f"- {point}")
    else:
        lines.append("- No key points available.")

    lines.append("")
    lines.append("## Recent Q&A")
    if chat_rows:
        for idx, row in enumerate(chat_rows, start=1):
            q, a, ts = row
            lines.append(f"### Q{idx} ({ts})")
            lines.append(f"**Question:** {q}")
            lines.append("")
            lines.append(f"**Answer:** {a}")
            lines.append("")
    else:
        lines.append("No chat history available for this paper yet.")

    return "\n".join(lines)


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


@app.route("/uploads/<path:filename>")
def uploads_proxy(filename):
    return send_from_directory(str(UPLOAD_FOLDER), filename)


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
    cur.execute("SELECT id, filename, created_at, uploaded_by, filepath FROM papers ORDER BY id DESC")
    papers = [dict(id=r[0], filename=r[1], created_at=r[2], uploaded_by=r[3], is_image=is_image_file(r[4])) for r in cur.fetchall()]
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
    
    if is_image_file(filename):
        text = "[IMAGE_FILE]"
    else:
        text = extract_text_from_pdf(dest)
        if not text:
            try:
                os.remove(dest)
            except:
                pass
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
    cur.execute("SELECT id, filename, text, uploaded_by, created_at, filepath FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    
    relative_path = Path(row[5]).name
    web_url = f"/uploads/{relative_path}"
    
    return jsonify({
        "id": row[0],
        "filename": row[1],
        "text": row[2],
        "uploaded_by": row[3],
        "created_at": row[4],
        "filepath": web_url,
        "is_image": is_image_file(row[5])
    })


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
    cur.execute("SELECT text, filepath FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "paper not found"}), 404
    text, filepath = row[0], row[1]
    summary = simple_summarize(text, filepath)
    key_points = extract_key_points(text, filepath)
    kp_list = [s.strip("- ").strip() for s in key_points.split("\n") if s.strip()][:8]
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
    cur.execute("SELECT text, filepath FROM papers WHERE id = ?", (paper_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return jsonify({"error": "paper not found"}), 404
    text, filepath = row[0], row[1]
    context = text
    answer = simple_qa(question, context, filepath)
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
        "SELECT id, filename, created_at, uploaded_by, filepath FROM papers WHERE filename LIKE ? ORDER BY id DESC",
        (f"%{q}%",),
    )
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(id=r[0], filename=r[1], created_at=r[2], uploaded_by=r[3], is_image=is_image_file(r[4])) for r in rows])


@app.route("/export/<int:paper_id>", methods=["GET"])
def export_research_brief(paper_id):
    if not session.get("username"):
        return jsonify({"error": "unauthorized"}), 403

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, filename, text, uploaded_by, created_at, filepath FROM papers WHERE id = ?",
        (paper_id,),
    )
    paper = cur.fetchone()
    if not paper:
        conn.close()
        return jsonify({"error": "paper not found"}), 404

    cur.execute(
        "SELECT question, answer, ts FROM chats WHERE paper_id = ? ORDER BY id DESC LIMIT 10",
        (paper_id,),
    )
    chats = cur.fetchall()
    conn.close()

    report_text = build_research_brief(paper, chats)
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]", "_", paper[1])
    export_name = f"research_brief_{paper_id}_{safe_name}.md"

    return jsonify({"filename": export_name, "content": report_text})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
