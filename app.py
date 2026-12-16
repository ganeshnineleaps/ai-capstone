
import os
import json

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session
)

from orchestration.workflow import run_assistant


app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY") or os.urandom(32)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)


# Convert Gemini/LangChain content into readable text
def to_text(value):

    if value is None:
        return ""

    if isinstance(value, str):
        return value

    if isinstance(value, list):

        parts = []

        for item in value:
            text = to_text(item)

            if text:
                parts.append(text)

        return "\n".join(parts)

    if isinstance(value, dict):

        # Gemini text content block
        if isinstance(value.get("text"), str):
            return value["text"]

        # Other nested content formats
        if "content" in value:
            return to_text(value["content"])

        return json.dumps(value, indent=2, ensure_ascii=False, default=str)

    # LangChain message-like objects
    if hasattr(value, "content"):
        return to_text(value.content)

    return str(value)


# Convert complex objects into JSON-safe values
def to_json_safe(value):

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    if isinstance(value, list):
        return [to_json_safe(item) for item in value]

    if isinstance(value, dict):
        return {
            str(key): to_json_safe(item)
            for key, item in value.items()
        }

    if hasattr(value, "model_dump"):
        return to_json_safe(value.model_dump())

    return str(value)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json(silent=True) or {}

    question = data.get("message", "")

    if not isinstance(question, str):
        return jsonify({"error": "Invalid question format"}), 400

    question = question.strip()

    if not question:
        return jsonify({"error": "Enter a question"}), 400

    history = session.get("history", [])

    try:

        result = run_assistant(
            question,
            history
        )

        # Normalize all output fields
        answer = to_text(
            result.get(
                "final_answer",
                "Unable to generate an answer."
            )
        )

        sql = to_text(
            result.get("sql_query", "")
        )

        analysis = to_text(
            result.get("analysis", "")
        )

        sources = to_json_safe(
            result.get("rag_sources", [])
        )

        # Save readable conversation history
        history.extend([
            {
                "role": "user",
                "content": question
            },
            {
                "role": "assistant",
                "content": answer
            }
        ])

        session["history"] = history[-12:]

        return jsonify({

            "answer": answer,

            "sql": sql,

            "analysis": analysis,

            "sources": sources

        })

    except Exception as e:

        app.logger.exception("Chat request failed")

        return jsonify({
            "error": str(e)
        }), 500


@app.route("/reset", methods=["POST"])
def reset():

    session.pop("history", None)

    return jsonify({
        "message": "Conversation cleared"
    })


if __name__ == "__main__":

    app.run(
        debug=False,
        host="127.0.0.1",
        port=5000
    )
