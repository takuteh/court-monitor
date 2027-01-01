import os
import requests
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

SLACK_WEBHOOK_URL = os.environ["SLACK_WEBHOOK_URL"]
LINE_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
LINE_GROUP_ID = os.environ["LINE_GROUP_ID"]
CHOUSEISAN_URL = os.environ.get("CHOUSEISAN_URL")

def send_line(message):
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

def get_weekday(date_str):
    target_date = datetime.strptime(date_str, "%Y-%m-%d")

    return ["月", "火", "水", "木", "金", "土", "日"][target_date.weekday()]

def notify_new_availability(candidates):
    if not candidates:
        return

    message = ["*【新しい空きコートが見つかりました🎾】*"]

    for item in candidates:
        weekday = get_weekday(item["date"])
        message.append(
            f"{item['date']}({weekday}) "
            f"{item['facility']} "
            f"{item['court']} "
            f"{item['time']} "
        )

    send_slack("\n".join(message))


def notify_reservation_success(candidate):
    weekday = get_weekday(candidate["date"])
    message = (
        "*【予約成功】*\n"
        f"日付: {candidate['date']}({weekday})\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}"
    )

    send_slack(message)


def notify_reservation_failure(candidate):
    weekday = get_weekday(candidate["date"])
    message = (
        "*【⚠予約失敗】*\n"
        f"日付: {candidate['date']}({weekday})\n"
        f"施設: {candidate['facility']}\n"
        f"コート: {candidate['court']}\n"
        f"時間: {candidate['time']}"
    )

    send_slack(message)


def notify_manual_confirmation(candidates):

    if not candidates:
        return

    message = ["*【⚠予約判断が必要です】*"]

    for item in candidates:
        weekday = get_weekday(item["date"])
        message.append(
            f"{item['date']}({weekday}) "
            f"{item['facility']} "
            f"{item['court']} "
            f"{item['time']} "
        )

    send_slack("\n".join(message))

def notify_chouseisan_update(candidate,is_test):
    weekday = get_weekday(candidate["date"])
    message = (
        "* 新しいコートを予約しました、予定を入力してください *\n"
        f"⚠期限⚠: {candidate['cancel_date']}\n"
        "\n"
        f"【日付】: {candidate['date']}({weekday})\n"
        f"【施設】: {candidate['facility']}\n"
        f"【コート】: {candidate['court']}\n"
        f"【時間】: {candidate['time']}\n"
        "\n"
        f"{CHOUSEISAN_URL}"
    )
    
    if is_test:
        send_slack(message)
    else:
        send_line(message)
    
if __name__ == "__main__":
    test_candidates = [{
            "date": "2027-01-17",
            "facility": "富勢運動場",
            "court": "庭球場人工芝１２面",
            "time": "13:00-15:00",
        },{
            "date": "2027-01-17",
            "facility": "富勢運動場",
            "court": "庭球場人工芝１２面",
            "time": "13:00-15:00",
        },
        
        ]

    test_candidate = {
            "date": "2027-01-17",
            "facility": "富勢運動場",
            "court": "庭球場人工芝１２面",
            "time": "13:00-15:00",
        }

    # notify_new_availability(test_candidates)
    notify_manual_confirmation(test_candidates)
    # notify_reservation_success(test_candidate)