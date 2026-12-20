
import os
import json
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse, parse_qs
from datetime import datetime

URL = "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"

# =================================
# 設定
# =================================

# 監視対象日（複数指定可能）
TARGET_DATES = [
    "2026-12-26",
    "2026-12-27",
    "2027-01-09",
    "2027-01-10",
    "2027-01-16",
    "2027-01-17",
]

# 監視間隔（秒）
POLL_INTERVAL_SECONDS = 300

# Slack Incoming Webhook URL
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")

# 前回の空き状況を保存するファイル
DATA_DIR = Path("/app/data")
STATE_FILE = DATA_DIR / "previous_availability.json"


# =================================
# 検索条件
# =================================

TARGET_TIME_SLOTS = {
    # "07:00-09:00",
    # "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    # "15:00-17:00",
    # "17:00-19:00",
    # "19:00-21:00",
}

# ナイター対応施設
NIGHT_FACILITIES = {
    "柏の葉庭球場",
    "富勢運動場",
    "中の橋運動広場",
}

# 時間帯（HTMLのセル位置と対応するため全枠を保持）
TIME_SLOTS = [
    "07:00-09:00",
    "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    "15:00-17:00",
    "17:00-19:00",
    "19:00-21:00",
]


# =================================
# 空き状況の抽出
# =================================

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


# =================================
# 予約サイトの検索
# =================================

def check_availability(browser, target_date):
    page = browser.new_page()

    try:
        target = datetime.strptime(target_date, "%Y-%m-%d")

        target_year = target.year
        target_month = target.month
        target_day = target.day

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

        today = datetime.now()

        current_months = today.year * 12 + today.month
        target_months = target_year * 12 + target_month

        month_diff = target_months - current_months

        if month_diff < 0:
            raise ValueError(f"過去の月は検索できません: {target_date}")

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

        # 空き状況の表示を待つ
        page.locator(".koma-area").first.wait_for()

        # =================================
        # 空き状況を抽出
        # =================================

        results = extract_availability(page)

        return results

    finally:
        page.close()


# =================================
# 前回の空き状況を読み込む
# =================================

def load_previous_availability():
    if not STATE_FILE.exists():
        return set()

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return set(json.load(f))


# =================================
# 空き状況を保存する
# =================================

def save_availability(results):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(
            sorted(results),
            f,
            ensure_ascii=False,
            indent=2
        )


# =================================
# 空き枠の識別キー
# =================================

def make_key(item):
    return (
        f'{item["date"]}|'
        f'{item["facility"]}|'
        f'{item["court"]}|'
        f'{item["time"]}'
    )


# =================================
# Slack通知
# =================================

def send_slack_notification(results):
    if not results:
        return

    lines = [
        "🎾 *テニスコートに新しい空きが出ました！*",
        "",
    ]

    for item in results:
        lines.append(
            f'・{item["date"]} '
            f'{item["facility"]} '
            f'{item["court"]} '
            f'{item["time"]}'
        )

    lines.extend([
        "",
        f"新しい空き枠: {len(results)}件",
    ])

    payload = {
        "text": "\n".join(lines)
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        SLACK_WEBHOOK_URL,
        data=data,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(
                f"Slack通知に失敗しました: HTTP {response.status}"
            )

    print("Slack通知を送信しました")


# =================================
# メイン監視処理
# =================================

def main():
    if not SLACK_WEBHOOK_URL:
        raise RuntimeError(
            "環境変数 SLACK_WEBHOOK_URL が設定されていません"
        )

    if not TARGET_DATES:
        raise ValueError("TARGET_DATESが空です")

    # 日付の形式・重複をチェック
    dates = [
        datetime.strptime(d, "%Y-%m-%d").strftime("%Y-%m-%d")
        for d in TARGET_DATES
    ]

    if len(dates) != len(set(dates)):
        raise ValueError("TARGET_DATESに重複があります")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("===== テニスコート空き状況監視開始 =====")
    print("監視対象日:")

    for date in dates:
        print(f"  - {date}")

    print(f"監視間隔: {POLL_INTERVAL_SECONDS}秒")

    previous = load_previous_availability()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            while True:
                try:
                    print(
                        f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
                        "空き状況を確認します"
                    )

                    # 全日程の空き状況
                    results = []

                    # 検索に失敗した日付があるか
                    failed_dates = []

                    for target_date in dates:
                        try:
                            print(f"検索中: {target_date}")

                            date_results = check_availability(
                                browser,
                                target_date
                            )

                            results.extend(date_results)

                            print(
                                f"  空き枠数: {len(date_results)}"
                            )

                        except Exception as e:
                            print(
                                f"  {target_date} の検索に失敗: {e}"
                            )
                            failed_dates.append(target_date)

                    # 一部でも検索に失敗した場合は、
                    # 不完全な結果で前回データを更新しない
                    if failed_dates:
                        print(
                            "検索失敗があるため、"
                            "今回は差分比較・保存をスキップします"
                        )

                    else:
                        current = {
                            make_key(item): item
                            for item in results
                        }

                        # 前回から新しく空いた枠
                        new_keys = set(current.keys()) - previous

                        new_results = [
                            current[key]
                            for key in sorted(new_keys)
                        ]

                        print(f"現在の空き枠数: {len(results)}")
                        print(f"新しい空き枠数: {len(new_results)}")

                        # 新しい空きがあればSlack通知
                        if new_results:
                            for item in new_results:
                                print(
                                    item["date"],
                                    item["facility"],
                                    item["court"],
                                    item["time"],
                                )

                            send_slack_notification(new_results)

                        # 通知が成功した場合、または通知不要の場合に保存
                        save_availability(list(current.keys()))
                        previous = set(current.keys())

                except Exception as e:
                    print(f"監視処理でエラーが発生しました: {e}")

                print(
                    f"{POLL_INTERVAL_SECONDS}秒後に再確認します"
                )

                time.sleep(POLL_INTERVAL_SECONDS)

        finally:
            browser.close()


if __name__ == "__main__":
    main()
