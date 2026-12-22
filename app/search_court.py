
import os
import json
import time
import urllib.request
import argparse
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from datetime import date, datetime

import yaml
from playwright.sync_api import sync_playwright


URL = "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"

# コンテナ内のデータ保存先
DATA_DIR = Path("/app/data")

# ナイター対応施設
NIGHT_FACILITIES = {
    "柏の葉庭球場",
    "富勢運動場",
    "中の橋運動広場",
}

# HTMLのセル位置と対応するため全枠を保持する
TIME_SLOTS = [
    "07:00-09:00",
    "09:00-11:00",
    "11:00-13:00",
    "13:00-15:00",
    "15:00-17:00",
    "17:00-19:00",
    "19:00-21:00",
]

WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日"]

# =================================
# YAML設定読み込み
# =================================

def load_config():
    parser = argparse.ArgumentParser(
        description="テニスコート空き状況監視"
    )

    parser.add_argument(
        "--config",
        required=True,
        help="YAML設定ファイルのパス",
    )

    args = parser.parse_args()

    config_path = Path(args.config)

    if not config_path.exists():
        raise FileNotFoundError(
            f"設定ファイルが見つかりません: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict):
        raise ValueError("YAML設定の形式が不正です")

    required = [
        "name",
        "dates",
        "facilities",
        "time_slots",
        "poll_interval",
    ]

    for key in required:
        if key not in config:
            raise ValueError(
                f"設定項目 '{key}' がありません"
            )

    # 日付を文字列に統一
    normalized_dates = []

    for d in config["dates"]:
        if isinstance(d, (date, datetime)):
            normalized_dates.append(d.strftime("%Y-%m-%d"))
        elif isinstance(d, str):
            normalized_dates.append(
                datetime.strptime(d, "%Y-%m-%d").strftime("%Y-%m-%d")
            )
        else:
            raise ValueError(f"不正な日付形式です: {d}")

    config["dates"] = normalized_dates

    # リスト形式のチェック
    if not isinstance(config["facilities"], list):
        raise ValueError("facilitiesはリスト形式にしてください")

    if not isinstance(config["time_slots"], list):
        raise ValueError("time_slotsはリスト形式にしてください")

    if not config["dates"]:
        raise ValueError("datesが空です")

    if not config["facilities"]:
        raise ValueError("facilitiesが空です")

    if not config["time_slots"]:
        raise ValueError("time_slotsが空です")

    # 施設名・時間帯を集合にする
    config["facilities"] = set(config["facilities"])
    config["time_slots"] = set(config["time_slots"])

    # 時間帯の妥当性チェック
    invalid_slots = config["time_slots"] - set(TIME_SLOTS)

    if invalid_slots:
        raise ValueError(
            f"不正な時間帯です: {sorted(invalid_slots)}"
        )

    # 監視間隔
    config["poll_interval"] = int(config["poll_interval"])

    if config["poll_interval"] <= 0:
        raise ValueError("poll_intervalは1以上にしてください")

    return config


# =================================
# 空き状況の抽出
# =================================

def extract_availability(page, target_facilities, target_time_slots):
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


# =================================
# 予約サイトの検索
# =================================

def check_availability(
    browser,
    target_date,
    target_facilities,
    target_time_slots,
):
    page = browser.new_page()

    try:
        target = datetime.strptime(target_date, "%Y-%m-%d")

        target_year = target.year
        target_month = target.month
        target_day = target.day

        page.goto(URL, wait_until="domcontentloaded")

        # 空き状況の確認
        page.locator('img[alt="空き状況の確認"]').click()
        page.get_by_text(
            "検索方法を選択してください。"
        ).wait_for()

        # 条件を指定して検索
        page.locator(
            'img[alt="条件を指定して検索"]'
        ).click()

        page.get_by_text("検索条件設定").wait_for()

        # テニスを選択
        with page.expect_navigation(wait_until="domcontentloaded"):
            page.locator(
                'select[name="Mokuteki01"]'
            ).select_option("007")

        # カレンダーの日付選択
        today = datetime.now()

        current_months = today.year * 12 + today.month
        target_months = target_year * 12 + target_month

        month_diff = target_months - current_months

        if month_diff < 0:
            raise ValueError(
                f"過去の月は検索できません: {target_date}"
            )

        # 対象月までカレンダーを進める
        for _ in range(month_diff):
            page.locator("a.day-next").click()

        # 指定日を選択
        yyyymm = target_year * 100 + target_month

        page.locator(
            f'a[onclick="doClickCalendar({yyyymm},{target_day});return false;"]'
        ).click()

        # 検索
        page.locator('input[name="searchBtn"]').click()

        page.wait_for_load_state("domcontentloaded")

        # 空き状況の表示を待つ
        page.locator(".koma-area").first.wait_for()

        # 空き状況を抽出
        results = extract_availability(
            page,
            target_facilities,
            target_time_slots,
        )

        return results

    finally:
        page.close()


# =================================
# 前回の空き状況を読み込む
# =================================

def load_previous_availability(state_file):
    if not state_file.exists():
        return set()

    try:
        with state_file.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            raise ValueError("状態ファイルの形式が不正です")

        return set(data)

    except (json.JSONDecodeError, ValueError) as e:
        print(f"状態ファイルの読み込みに失敗しました: {e}")
        raise RuntimeError(
            "状態ファイルが破損しています。"
            "内容を確認するか削除してください。"
        ) from e


# =================================
# 空き状況を保存する
# =================================

def save_availability(results, state_file):
    state_file.parent.mkdir(parents=True, exist_ok=True)

    # 一時ファイルに書き込んでから置き換える
    temp_file = state_file.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as f:
        json.dump(
            sorted(results),
            f,
            ensure_ascii=False,
            indent=2,
        )

    temp_file.replace(state_file)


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
def format_date_with_weekday(date_str):
    d = datetime.strptime(date_str, "%Y-%m-%d")
    weekday = WEEKDAYS[d.weekday()]
    return f"{date_str}({weekday})"

def send_slack_notification(new_results, current_results, name):
    if not new_results:
        return

    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")

    if not webhook_url:
        raise RuntimeError(
            "環境変数 SLACK_WEBHOOK_URL が設定されていません"
        )

    lines = [
        f"🎾 *{name}：テニスコートに新しい空きが出ました！*",
        "",
        "*新しく空いた予約枠*",
    ]

    for item in new_results:
        lines.append(
            f'・{format_date_with_weekday(item["date"])} '
            f'{item["facility"]} '
            f'{item["court"]} '
            f'{item["time"]}'
        )

    lines.extend([
        "",
        f"新しい空き枠: {len(new_results)}件",
        "",
        "*現在の空き状況一覧*",
    ])

    if not current_results:
        lines.append("現在、空き枠はありません")
    else:
        # 日付・施設・コートごとにまとめる
        grouped = {}

        for item in sorted(
            current_results,
            key=lambda x: (
                x["date"],
                x["facility"],
                x["court"],
                x["time"],
            ),
        ):
            key = (
                item["date"],
                item["facility"],
                item["court"],
            )

            grouped.setdefault(key, []).append(item["time"])

        for (target_date, facility, court), slots in grouped.items():
            lines.append(
                f"・{format_date_with_weekday(target_date)} "
                f"{facility} {court}"
            )
            lines.append(
                f"  {'、'.join(slots)}"
            )

    payload = {
        "text": "\n".join(lines)
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        webhook_url,
        data=data,
        headers={
            "Content-Type": "application/json"
        },
        method="POST",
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
    config = load_config()

    name = config["name"]
    dates = config["dates"]
    target_facilities = config["facilities"]
    target_time_slots = config["time_slots"]
    poll_interval = config["poll_interval"]

    # 日付の重複チェック
    if len(dates) != len(set(dates)):
        raise ValueError("datesに重複があります")

    # サークルごとに状態ファイルを分離
    state_name = "".join(
        c if c.isalnum() or c in "-_" else "_"
        for c in name
    )

    state_file = DATA_DIR / state_name / "previous_availability.json"

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("===== テニスコート空き状況監視開始 =====")
    print(f"サークル: {name}")

    print("監視対象日:")
    for d in dates:
        print(f"  - {d}")

    print("監視対象施設:")
    for facility in sorted(target_facilities):
        print(f"  - {facility}")

    print("監視対象時間帯:")
    for slot in sorted(target_time_slots):
        print(f"  - {slot}")

    print(f"監視間隔: {poll_interval}秒")
    print(f"状態ファイル: {state_file}")

    previous = load_previous_availability(state_file)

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

                    # 検索に失敗した日付
                    failed_dates = []

                    for target_date in dates:
                        try:
                            print(f"検索中: {target_date}")

                            date_results = check_availability(
                                browser,
                                target_date,
                                target_facilities,
                                target_time_slots,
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

                    # 一部でも失敗した場合は状態を更新しない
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

                        print(f"現在の空き枠数: {len(current)}")
                        print(f"新しい空き枠数: {len(new_results)}")

                        if new_results:
                            for item in new_results:
                                print(
                                    item["date"],
                                    item["facility"],
                                    item["court"],
                                    item["time"],
                                )

                            # 通知に成功してから状態を保存
                            send_slack_notification(
                                new_results,
                                list(current.values()),
                                name,
                            )

                        save_availability(
                            list(current.keys()),
                            state_file,
                        )

                        previous = set(current.keys())

                except Exception as e:
                    print(
                        f"監視処理でエラーが発生しました: {e}"
                    )

                print(
                    f"{poll_interval}秒後に再確認します"
                )

                time.sleep(poll_interval)

        finally:
            browser.close()


if __name__ == "__main__":
    main()
