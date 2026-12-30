import os
import requests
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

SLACK_WEBHOOK_URL = os.environ["SLACK_WEBHOOK_URL"]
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

def send_slack(message):
    response = requests.post(
        SLACK_WEBHOOK_URL,
        json={"text": message},
        timeout=10,
    )
    response.raise_for_status()

def format_candidate(item):
    target_date = datetime.strptime(item["date"], "%Y-%m-%d")
    weekday = ["月", "火", "水", "木", "金", "土", "日"][target_date.weekday()]

    return (
        f"{target_date.strftime('%Y-%m-%d')}({weekday}) "
        f"{item['facility']} {item['court']} {item['time']}"
    )

def notify_new_availability(candidates):
    if not candidates:
        return

    message = ["*【新しい空きコートが見つかりました🎾】*"]

    for item in candidates:
        message.append(format_candidate(item))

    send_slack("\n".join(message))


def notify_reservation_success(candidate):
    message = (
        "【予約成功】\n"
        f"日付: {candidate['date']}\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}"
    )

    send_slack(message)


def notify_reservation_failure(candidate):
    message = (
        "【予約失敗】\n"
        f"日付: {candidate['date']}\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}"
    )

    send_slack(message)


def notify_manual_confirmation(candidates):
    if not candidates:
        return

    message = ["【予約判断が必要です】"]

    for item in candidates:
        message.append(
            f"\n日付: {item['date']}\n"
            f"施設: {item['facility']}\n"
            f"コート: {item['court']}\n"
            f"時間: {item['time']}"
        )

    send_slack("\n".join(message))

def notify_chouseisan_update(candidate):
    message = (
        "新しいコートを予約しました、予定を入力してください\n"
        f"日付: {candidate['date']}\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}\n"
        "\n"
        f"{CHOUSEISAN_URL}"
    )

    send_line(message)
    
if __name__ == "__main__":
    test_candidates = [
        {
            "date": "2027-01-10",
            "facility": "富勢運動場",
            "court": "庭球場人工芝４面",
            "time": "13:00-15:00",
        }
    ]

    notify_new_availability(test_candidates)
