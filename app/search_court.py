from playwright.sync_api import sync_playwright
from urllib.parse import urlparse, parse_qs
from datetime import datetime

URL = "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"

# =================================
# 検索条件
# =================================

target_year = 2026
target_month = 12
target_day = 27

# 検索対象の時間帯
TARGET_TIME_SLOTS = {
    "07:00-09:00",
    "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    "15:00-17:00",
    "17:00-19:00",
    "19:00-21:00",
}

# ナイター対応施設
NIGHT_FACILITIES = {
    "柏の葉庭球場",
    "富勢運動場",
    "中の橋運動広場",
}

# 時間帯
TIME_SLOTS = [
    "07:00-09:00",
    "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    "15:00-17:00",
    "17:00-19:00",
    "19:00-21:00",
]

def extract_availability(page):
    results = []

    areas = page.locator(".koma-area")

    for i in range(areas.count()):
        area = areas.nth(i)

        # 施設名
        facility = area.locator("h3").inner_text().strip()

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
            params = parse_qs(urlparse(href).query)

            date = params["UseDate"][0]
            date = datetime.strptime(
                date, "%Y%m%d"
            ).strftime("%Y-%m-%d")

            # ステータスセル
            cells = table.locator("tr td:not(.name)")

            for k in range(min(cells.count(), max_slots, len(TIME_SLOTS))):
                status = cells.nth(k).inner_text().strip()

                if status == "○" and TIME_SLOTS[k] in TARGET_TIME_SLOTS:
                    results.append({
                        "date": date,
                        "facility": facility,
                        "court": court,
                        "time": TIME_SLOTS[k],
                    })

    return results


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    page.goto(URL, wait_until="domcontentloaded")

    # 空き状況の確認
    page.locator('img[alt="空き状況の確認"]').click()
    page.get_by_text("検索方法を選択してください。").wait_for()

    # 条件を指定して検索
    page.locator('img[alt="条件を指定して検索"]').click()
    page.get_by_text("検索条件設定").wait_for()

    # テニスを選択
    with page.expect_navigation(wait_until="domcontentloaded"):
        page.locator(
            'select[name="Mokuteki01"]'
        ).select_option("007")

    # =================================
    # カレンダーの日付選択
    # =================================

    # 現在の日付を取得
    today = datetime.now()

    # 現在の年月から検索対象の年月までの月数を計算
    current_months = today.year * 12 + today.month
    target_months = target_year * 12 + target_month

    month_diff = target_months - current_months

    if month_diff < 0:
        raise ValueError("過去の月は検索できません")

    # 対象月までカレンダーを進める
    for _ in range(month_diff):
        page.locator("a.day-next").click()

    # 指定日を選択
    yyyymm = target_year * 100 + target_month

    page.locator(
        f'a[onclick="doClickCalendar({yyyymm},{target_day});return false;"]'
    ).click()

    # =================================
    # 検索
    # =================================

    page.locator('input[name="searchBtn"]').click()
    page.wait_for_load_state("domcontentloaded")

    # =================================
    # 空き状況を抽出
    # =================================

    results = extract_availability(page)

    print("===== 空き状況 =====")

    for item in results:
        print(
            item["date"],
            item["facility"],
            item["court"],
            item["time"],
        )

    print(f"\n空き枠数: {len(results)}")

    # =================================
    # HTML・スクリーンショット保存
    # =================================

    with open(
        "/app/data/search_method.html",
        "w",
        encoding="utf-8"
    ) as f:
        f.write(page.content())

    page.screenshot(
        path="/app/data/search_method.png",
        full_page=True
    )

    browser.close()