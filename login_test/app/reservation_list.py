import os
from playwright.sync_api import sync_playwright
from datetime import datetime
import re
from dotenv import load_dotenv
from kashiwashi_login import main as login

def normalize_reservation_date(text):
    match = re.search(
        r"令和\s*(\d+)年\s*(\d+)月\s*(\d+)日",
        text
    )

    if not match:
        return None

    year, month, day = map(int, match.groups())

    return datetime(
        2018 + year,
        month,
        day
    ).date().isoformat()

def parse_reiwa_datetime(text):
    """
    令和表記を西暦に変換する。
    """

    match = re.search(
        r"令和\s*(\d+)年\s*(\d+)月\s*(\d+)日",
        text
    )

    if not match:
        return None

    year, month, day = map(int, match.groups())

    time_match = re.search(r"(\d{1,2}:\d{2})", text)

    if not time_match:
        return None

    return datetime(
        2018 + year,
        month,
        day,
        *map(int, time_match.group(1).split(":"))
    ).isoformat(timespec="minutes")


def get_reservations(page):
    """
    現在の予約一覧をすべて取得する。
    """

    page.locator(
        'img[alt="申込み状況の確認、取消"]'
    ).click()

    page.get_by_text(
        "抽選の落選、予約の取消等は「履歴の確認」画面でご確認ください。"
    ).wait_for()

    reservations = []

    rows = page.locator("tbody tr")

    for i in range(rows.count()):

        row = rows.nth(i)
        cells = row.locator("td")

        if cells.count() != 7:
            continue

        date_time = [
            x.strip()
            for x in cells.nth(3).inner_text().splitlines()
            if x.strip()
        ]

        facility = [
            x.strip()
            for x in cells.nth(4).inner_text().splitlines()
            if x.strip()
        ]

        deadline_text = cells.nth(5).inner_text().strip()

        if len(date_time) < 2 or len(facility) < 2:
            continue

        cancel_deadline = (
            parse_reiwa_datetime(deadline_text)
            if deadline_text != "-"
            else None
        )

        reservations.append({
            "status": cells.nth(0).inner_text().strip(),
            "reception_number": cells.nth(1).inner_text().strip(),
            "reservation_number": cells.nth(2).inner_text().strip(),
            "date": normalize_reservation_date(date_time[0]),
            "time": date_time[1],
            "facility": facility[0],
            "court": facility[1],
            "cancel_deadline": cancel_deadline,
        })

    return reservations

if __name__ == "__main__":
    load_dotenv()

    USER_ID = os.environ.get("RESERVATION_USER_ID")
    PASSWORD = os.environ.get("RESERVATION_PASSWORD")

    if not USER_ID or not PASSWORD:
        raise RuntimeError(
            "ログインIDまたはパスワードが設定されていません"
        )

    test = {
        "date": "2027-01-14",
        "facility": "柏の葉庭球場",
        "court": "庭球場人工芝１面",
        "time_slots": ["15:00-17:00"],
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            login(page)

            reservations = get_reservations(page)
            for reservation in reservations:
                print(reservation)
        finally:
            browser.close()
