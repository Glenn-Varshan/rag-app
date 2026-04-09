from flask import Flask, request, jsonify
from db import init_db
from rag import ingest, answer, extract_text
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

init_db()

@app.route("/ingest", methods=["POST"])
def ingest_text():
    data = request.get_json()
    title = data.get("title")
    text = data.get("text")
    if not title or not text:
        return jsonify({"error": "Title and text are required"}), 400
    num_chunks = ingest(title, text)
    return jsonify({"message": f"Ingested {num_chunks} chunks from '{title}'"})

@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    file = request.files["file"]
    filename = file.filename
    try:
        text = extract_text(filename, file.read())
        num_chunks = ingest(filename, text)
        return jsonify({"message": f"Ingested {num_chunks} chunks from '{filename}'"})
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json()
    question = data.get("question")
    if not question:
        return jsonify({"error": "No question provided"}), 400
    response, sources = answer(question)
    return jsonify({"answer": response, "sources": sources})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)