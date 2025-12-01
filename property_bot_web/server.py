from flask import Flask, render_template, request, jsonify
from bot_logic import get_bot_response

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json() or {}
    message = data.get("message", "")
    reply = get_bot_response(message)
    return jsonify({"reply": reply})


if __name__ == "__main__":
    app.run(debug=True)
