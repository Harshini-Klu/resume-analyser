from flask import Flask, request, render_template_string
import fitz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import mysql.connector
import re

app = Flask(__name__)

NOISE_WORDS = {"and", "the", "with", "for", "are", "you", "our", "this", "that",
               "have", "will", "from", "they", "your", "looking", "required",
               "experience", "using", "use", "also", "into", "such", "well"}

# ── MySQL Connection ──
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="9999",  # 👈 replace with your MySQL password
        database="resume_analyser"
    )

def save_to_db(resume_name, score, missing):
    db = get_db()
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO results (resume_name, match_score, missing_keywords) VALUES (%s, %s, %s)",
        (resume_name, score, ", ".join(missing))
    )
    db.commit()
    cursor.close()
    db.close()

def get_history():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT resume_name, match_score, missing_keywords, analysed_at FROM results ORDER BY analysed_at DESC LIMIT 5")
    rows = cursor.fetchall()
    cursor.close()
    db.close()
    return rows

def clean(text):
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', '', text)
    return text

def extract_text_from_pdf(file):
    text = ""
    pdf = fitz.open(stream=file.read(), filetype="pdf")
    for page in pdf:
        text += page.get_text()
    return clean(text)

def analyse(resume_text, job_text):
    vectorizer = TfidfVectorizer()
    vectors = vectorizer.fit_transform([resume_text, job_text])
    score = cosine_similarity(vectors[0], vectors[1])[0][0]
    match_percent = round(score * 100, 2)

    job_keywords = set(job_text.split())
    resume_keywords = set(resume_text.split())
    missing = [w for w in job_keywords
               if w not in resume_keywords
               and len(w) > 4
               and w not in NOISE_WORDS]
    missing = list(set(missing))[:10]

    return match_percent, missing

HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>Resume Analyser</title>
    <style>
        body { font-family: Arial; max-width: 750px; margin: 50px auto; background: #f4f4f4; }
        h1, h2 { color: #1A3C6E; }
        input, textarea { width: 100%; padding: 10px; margin: 10px 0; border-radius: 6px; border: 1px solid #ccc; }
        button { background: #2E75B6; color: white; padding: 12px 30px; border: none; border-radius: 6px; cursor: pointer; font-size: 16px; }
        .result { background: white; padding: 20px; border-radius: 8px; margin-top: 20px; }
        .score { font-size: 48px; font-weight: bold; color: #1A3C6E; }
        .good { color: green; } .average { color: orange; } .low { color: red; }
        table { width: 100%; border-collapse: collapse; margin-top: 10px; background: white; border-radius: 8px; }
        th { background: #1A3C6E; color: white; padding: 10px; }
        td { padding: 8px 10px; border-bottom: 1px solid #eee; }
    </style>
</head>
<body>
    <h1>🤖 AI Resume Analyser</h1>
    <form method="POST" enctype="multipart/form-data">
        <label>Upload Resume (PDF):</label>
        <input type="file" name="resume" accept=".pdf" required>
        <label>Paste Job Description:</label>
        <textarea name="job_desc" rows="6" placeholder="Paste the job description here..." required></textarea>
        <button type="submit">Analyse Resume</button>
    </form>

    {% if score is not none %}
    <div class="result">
        <p>Match Score:</p>
        <div class="score {% if score >= 60 %}good{% elif score >= 40 %}average{% else %}low{% endif %}">
            {{ score }}%
        </div>
        <p>
            {% if score >= 60 %}✅ Strong Match!
            {% elif score >= 40 %}⚠️ Moderate Match — improve missing skills
            {% else %}❌ Low Match — resume needs more relevant keywords
            {% endif %}
        </p>
        <h3>Missing Keywords:</h3>
        <ul>{% for word in missing %}<li>{{ word }}</li>{% endfor %}</ul>
    </div>
    {% endif %}

    <h2>📊 Recent Analyses</h2>
    <table>
        <tr><th>Resume</th><th>Score</th><th>Missing Skills</th><th>Date</th></tr>
        {% for row in history %}
        <tr>
            <td>{{ row[0] }}</td>
            <td>{{ row[1] }}%</td>
            <td>{{ row[2] }}</td>
            <td>{{ row[3] }}</td>
        </tr>
        {% endfor %}
    </table>
</body>
</html>
'''

@app.route("/", methods=["GET", "POST"])
def index():
    score = None
    missing = []
    if request.method == "POST":
        resume_file = request.files["resume"]
        resume_name = resume_file.filename
        job_desc = clean(request.form["job_desc"])
        resume_text = extract_text_from_pdf(resume_file)
        score, missing = analyse(resume_text, job_desc)
        save_to_db(resume_name, score, missing)
    history = get_history()
    return render_template_string(HTML, score=score, missing=missing, history=history)

if __name__ == "__main__":
    app.run(debug=True)