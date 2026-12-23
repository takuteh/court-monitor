import os
from datetime import datetime, date

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from login import main as login


URL = "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"


def to_reiwa_date(target_date):
    """
    YYYY-MM-DD を令和の日付表記に変換する。
    """
    target = date.fromisoformat(target_date)

    reiwa_year = target.year - 2018

    return (
        f"令和 {reiwa_year}年 "
        f"{target.month}月{target.day}日"
    )


def cancel(page, candidate):
    """
    取消対象の予約を探して詳細画面を開く。
    """

    # 申込み状況の確認、取消
    page.locator(
        'img[alt="申込み状況の確認、取消"]'
    ).click()

    page.get_by_text(
        "抽選の落選、予約の取消等は「履歴の確認」画面でご確認ください。"
    ).wait_for()

    # 日付を令和表記に変換
    target_date = to_reiwa_date(candidate["date"])

    # 複数時間帯を1つの時間範囲にまとめる
    target_time = (
        candidate["time_slots"][0].split("-")[0]
        + "-"
        + candidate["time_slots"][-1].split("-")[1]
    )

    # 予約一覧を取得
    rows = page.locator("tbody tr")

    for i in range(rows.count()):

        row = rows.nth(i)
        cells = row.locator("td")

        if cells.count() != 7:
            continue

        status = cells.nth(0).inner_text().strip()

        date_time = [
            line.strip()
            for line in cells.nth(3).inner_text().splitlines()
            if line.strip()
        ]

        facility = [
            line.strip()
            for line in cells.nth(4).inner_text().splitlines()
            if line.strip()
        ]

        if len(date_time) < 2 or len(facility) < 2:
            continue

        # キャンセル対象と一致するか確認
        if (
            status == "予約"
            and target_date in date_time[0]
            and target_time == date_time[1]
            and candidate["facility"] == facility[0]
            and candidate["court"] == facility[1]
        ):
            print("キャンセル対象を発見")

            # 対象行の詳細ボタンをクリック
            row.locator("a.disp-bt").click()

            page.wait_for_load_state("domcontentloaded")

            page.locator(
                'input[value="取消"]'
            ).click()

            page.locator(
                'input[value="取消"]'
            ).click()

            page.screenshot(
                path="/app/app/current_page.png",
                full_page=True
            )

            print("キャンセルが成功しました")

            return True

    print("該当する予約が見つかりません")

    return False


def main(page, target_date, facility, court, time_slots):

    candidate = {
        "date": target_date,
        "facility": facility,
        "court": court,
        "time_slots": time_slots,
    }

    return cancel(page, candidate)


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

            main(
                page,
                test["date"],
                test["facility"],
                test["court"],
                test["time_slots"],
            )

        finally:
            browser.close()