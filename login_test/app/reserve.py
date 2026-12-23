import os

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from login import main as login, URL

def open_candidate(page, candidate):
    from datetime import date, datetime

    # 予約・抽選の申込
    page.locator('img[alt="予約・抽選の申込"]').click()

    page.get_by_text(
        "検索方法を選択してください。"
    ).wait_for()

    # 条件を指定して検索
    page.locator('img[alt="条件を指定して検索"]').click()

    page.get_by_text(
        "検索条件設定"
    ).wait_for()

    # テニスを選択
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator(
            'select[name="Mokuteki01"]'
        ).select_option("007")

    # ここから既存の処理
    target_date = date.fromisoformat(candidate["date"])

    today = datetime.now().date()

    month_diff = (
        target_date.year * 12 + target_date.month
        - today.year * 12 - today.month
    )

    if month_diff < 0:
        raise ValueError("過去の日付は予約できません")

    for _ in range(month_diff):
        page.locator("a.day-next").click()

    yyyymm = target_date.year * 100 + target_date.month

    page.locator(
        f'a[onclick="doClickCalendar({yyyymm},{target_date.day});return false;"]'
    ).click()

    # 検索
    page.locator('input[name="searchBtn"]').click()

    page.wait_for_load_state("domcontentloaded")
    page.locator(".koma-area").first.wait_for()

    # 施設・コート選択
    area = page.locator(".koma-area").filter(
        has=page.locator("h3", has_text=candidate["facility"])
    )

    area.get_by_role(
        "link",
        name=candidate["court"]
    ).click()

    page.get_by_text(
        "希望する時間帯を選択し、「予約へ」をクリックしてください。"
    ).wait_for()


def reserve_court(page, candidate):
    """
    候補を受け取って予約する。
    """

    open_candidate(page, candidate)

    slots = {}

    elements = page.locator('input[name^="hdntimefrom["]')

    for i in range(elements.count()):
        start = page.locator(
            f'input[name="hdntimefrom[{i}]"]'
        ).get_attribute("value")

        end = page.locator(
            f'input[name="hdntimeto[{i}]"]'
        ).get_attribute("value")

        status = page.locator(
            f'input[name="hiddenMark[{i}]"]'
        ).get_attribute("value")

        if not start or not end:
            continue

        time_range = (
            f"{start[:2]}:{start[2:]}-"
            f"{end[:2]}:{end[2:]}"
        )

        slots[time_range] = {
            "index": i,
            "status": status,
        }

    unavailable = [
        t for t in candidate["time_slots"]
        if t not in slots or slots[t]["status"] != "○"
    ]

    if unavailable:
        print("空きがないため予約を中止:", unavailable)
        return False

    for time_range in candidate["time_slots"]:
        index = slots[time_range]["index"]
        page.locator(f"#time{index}").click()

    page.locator('input[name="yoyakuSubmit"]').click()

    page.get_by_text(
        "申込み内容を確認し、利用人数を入力後、申込みボタンを押してください。"
    ).wait_for()

    page.locator('input[title="一般"]').fill(
        str(candidate["people"])
    )

    page.locator(
        'input[name="apply"][type="submit"]'
    ).click()

    page.get_by_text(
        "予約申込を受け付けました。"
    ).wait_for()

    print("予約申込を受け付けました")

    return True


def main(target_date, facility, court, time_slots, people):

    load_dotenv()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            login(page)

            reserve_court(page, candidate)

            page.screenshot(
                path=os.path.join(
                    os.path.dirname(__file__),
                    "current_page.png",
                ),
                full_page=True,
            )

        finally:
            browser.close()


if __name__ == "__main__":
    candidate = {
        "date": "2027-01-14",
        "facility": "富勢運動場",
        "court": "庭球場人工芝１０面",
        "time_slots": ["13:00-15:00","15:00-17:00"],
        "people": 5,
    }

    main(
        candidate["date"],
        candidate["facility"],
        candidate["court"],
        candidate["time_slots"],
        candidate["people"]
    )