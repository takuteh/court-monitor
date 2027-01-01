import os
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from datetime import date

from chouseisan_login import main as login

CHOUSEISAN_EVENT_NAME = os.environ.get("CHOUSEISAN_EVENT_NAME")

def create_chouseisan_candidate(candidate):
    target_date = date.fromisoformat(candidate["date"])

    weekday = ["月", "火", "水", "木", "金", "土", "日"][target_date.weekday()]

    # 時間を短縮（15:00-17:00 → 15-17）
    time_text = candidate["time"].replace(":00", "")

    # 施設名を短縮
    facility_names = {
        "柏ビレジ近隣センター": "柏ビレジ",
        "大津ヶ丘中央公園運動場": "大津ヶ丘",
        "柏の葉庭球場": "柏の葉",
        "逆井運動場": "逆井",
        "しいの木台公園庭球場": "しいの木台",
        "新十余二第二公園庭球場": "新十余二",
        "塚崎運動場": "塚崎",
        "手賀の丘公園運動場": "手賀の丘",
        "富勢運動場": "富勢",
        "中の橋運動広場": "中の橋",
        "松葉第二近隣公園庭球場": "松葉",
    }

    facility = facility_names.get(
        candidate["facility"],
        candidate["facility"]
    )

    # コート名から面数を抽出
    import re
    match = re.search(r"(\d+)面", candidate["court"])
    court = f"{match.group(1)}面" if match else candidate["court"]

    return f"{target_date.month}/{target_date.day}({weekday}) {time_text} {facility}{court}"


def main(candidate):

    load_dotenv()

    candidate_text = create_chouseisan_candidate(candidate)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            login(page)

            page.get_by_role("heading", name=CHOUSEISAN_EVENT_NAME).click()
            page.get_by_text(CHOUSEISAN_EVENT_NAME).wait_for()

            page.get_by_text("幹事メニュー", exact=True).click()
            page.get_by_text("イベントを編集する", exact=True).click()

            # 日程候補を追加
            page.locator('textarea[name="kouho_add"]').fill(candidate_text)

            # 保存
            page.get_by_text("編集内容を保存", exact=True).click()

            page.screenshot(
                path="/app/screenshot.png",
                full_page=True
            )

            return True

        finally:
            browser.close()


if __name__ == "__main__":

    candidate = {
        "date": "2027-01-10",
        "facility": "松葉第二近隣公園庭球場",
        "court": "庭球場人工芝４面",
        "time": "15:00-17:00",
    }

    main(candidate)