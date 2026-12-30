
import os
import hmac
import base64
import hashlib

from flask import Flask, request, abort
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

LINE_CHANNEL_ACCESS_TOKEN = "2495cb170872289681cc30412f56053e"


def verify_signature(body, signature):
    digest = hmac.new(
        LINE_CHANNEL_ACCESS_TOKEN.encode("utf-8"),
        body,
        hashlib.sha256
    ).digest()

    expected = base64.b64encode(digest).decode("utf-8")

    return hmac.compare_digest(expected, signature or "")


@app.route("/callback", methods=["POST"])
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data()

    # Webhook署名検証
    if not verify_signature(body, signature):
        abort(400)

    data = request.get_json()

    for event in data.get("events", []):
        source = event.get("source", {})

        if source.get("type") == "group":
            group_id = source.get("groupId")

            print("=" * 50)
            print("Group ID:", group_id)
            print("=" * 50)

    return "OK", 200


@app.route("/", methods=["GET"])
def index():
    return "LINE Group ID Receiver is running"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
