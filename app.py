from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session
)

from orchestration.workflow import run_assistant

app = Flask(__name__)

app.secret_key = "deliveryiq-development-secret"


@app.route("/")
def home():

    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():

    data = request.get_json()

    question = data.get("message", "").strip()

    if not question:
        return jsonify({"error": "Enter a question"}), 400

    history = session.get("history", [])

    try:

        result = run_assistant(
            question,
            history
        )

        answer = result.get(
            "final_answer",
            "Unable to generate an answer."
        )

        history.extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])

        session["history"] = history[-12:]

        return jsonify({

            "answer": answer,

            "sql": result.get("sql_query", ""),

            "analysis": result.get("analysis", ""),

            "sources": result.get("rag_sources", [])

        })

    except Exception as e:

        app.logger.exception("Chat request failed")

        return jsonify({"error": str(e)}), 500


@app.route("/reset", methods=["POST"])
def reset():

    session.pop("history", None)

    return jsonify({"message": "Conversation cleared"})


if __name__ == "__main__":

    app.run(
        debug=True,
        port=5000
    )