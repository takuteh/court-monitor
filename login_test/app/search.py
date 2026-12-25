from datetime import date
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from datetime import date, datetime
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

TIME_SLOTS = [
    "07:00-09:00",
    "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    "15:00-17:00",
    "17:00-19:00",
    "19:00-21:00",
]

NIGHT_FACILITIES = [
    "柏の葉庭球場",
    "富勢運動場",
    "中の橋運動広場",
]


def extract_availability(page, target_date, target_facilities, target_time_slots):
    results = []

    areas = page.locator(".koma-area")

    for i in range(areas.count()):
        area = areas.nth(i)

        # 施設名
        facility = area.locator("h3").inner_text().strip()

        # 対象施設以外はスキップ
        if facility not in target_facilities:
            continue

        # ナイター対応施設は7枠、それ以外は5枠
        max_slots = 7 if facility in NIGHT_FACILITIES else 5

        tables = area.locator("table.koma-table")

        for j in range(tables.count()):
            table = tables.nth(j)

            link = table.locator("td.name a")

            # ヘッダー用テーブルはスキップ
            if link.count() == 0:
                continue

            court = link.inner_text().strip()

            # URLから利用日を取得
            href = link.get_attribute("href")

            if not href:
                continue

            params = parse_qs(urlparse(href).query)

            if "UseDate" not in params:
                continue

            target_day = params["UseDate"][0]

            result_date = datetime.strptime(
                target_day, "%Y%m%d"
            ).strftime("%Y-%m-%d")

            # ステータスセル
            cells = table.locator("tr td:not(.name)")

            for k in range(
                min(cells.count(), max_slots, len(TIME_SLOTS))
            ):
                status = cells.nth(k).inner_text().strip()

                if (
                    status == "○"
                    and TIME_SLOTS[k] in target_time_slots
                ):
                    results.append({
                        "date": result_date,
                        "facility": facility,
                        "court": court,
                        "time": TIME_SLOTS[k],
                    })

    return results


def check_availability(browser, target_date, target_facilities, target_time_slots):
    page = browser.new_page()

    try:
        # 空き状況の確認
        page.goto(
            "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"
        )

        page.locator('img[alt="空き状況の確認"]').click()

        page.locator(
            'img[alt="条件を指定して検索"]'
        ).click()

        page.locator(
            'select[name="Mokuteki01"]'
        ).select_option("007")

        target = date.fromisoformat(target_date)

        # 対象年月までカレンダーを進める
        today = date.today()

        month_diff = (
            target.year * 12 + target.month
            - today.year * 12 - today.month
        )

        for _ in range(month_diff):
            page.locator("a.day-next").click()

        yyyymm = target.strftime("%Y%m")

        page.locator(
            f'a[onclick="doClickCalendar({yyyymm},{target.day});return false;"]'
        ).click()

        page.locator('input[name="searchBtn"]').click()

        page.locator(".koma-area").first.wait_for()

        return extract_availability(
            page,
            target_date,
            target_facilities,
            target_time_slots,
        )

    finally:
        page.close()

if __name__ == "__main__":
    target_dates = [
        "2027-01-08",
        "2027-01-11",
    ]

    target_facilities = {
        "富勢運動場",
        "柏の葉庭球場",
    }

    target_time_slots = {
        "11:00-13:00",
        "13:00-15:00",
        "15:00-17:00",
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            for target_date in target_dates:

                print(f"\n{'=' * 50}")
                print(f"検索日: {target_date}")
                print(f"{'=' * 50}")

                results = check_availability(
                    browser,
                    target_date,
                    target_facilities,
                    target_time_slots,
                )

                if not results:
                    print("空きはありません")
                    continue

                for item in results:
                    print(
                        f"{item['date']} | "
                        f"{item['facility']} | "
                        f"{item['court']} | "
                        f"{item['time']}"
                    )

                print(f"\n合計: {len(results)}件")

        finally:
            browser.close()