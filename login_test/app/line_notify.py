
import os
import requests
from dotenv import load_dotenv

load_dotenv()

LINE_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
LINE_GROUP_ID = os.environ["LINE_GROUP_ID"]

def send_line(message: str):
    url = "https://api.line.me/v2/bot/message/push"

    headers = {
        "Authorization": f"Bearer {LINE_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "to": LINE_GROUP_ID,
        "messages": [
            {
                "type": "text",
                "text": message
            }
        ]
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=10
    )

    response.raise_for_status()
    print("LINE notification sent")

def test_chouseisan():

    # テスト用candidate
    candidate = {
        "date": "2027-01-10",
        "facility": "富勢運動場",
        "court": "庭球場人工芝4面",
        "time": "15:00-17:00",
    }

    # Slack通知
    message = (
        "[TEST] 調整さんに候補を追加しました\n"
        f"日付: {candidate['date']}\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}\n"
        "\n"
        "https://chouseisan.com/s?h=deb44c823c2a428b9683ad8fccc046e7"
    )

    send_line(message)
if __name__ == "__main__":
    test_chouseisan()
