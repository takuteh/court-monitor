import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo
from collections import defaultdict

from playwright.sync_api import sync_playwright

from config import load_config
from search import check_availability
from login import main as login
from reserve import reserve_court
from state import init_state, update_availability, cleanup_old_states
import priority

from notify import (
    notify_new_availability,
    notify_reservation_success,
    notify_reservation_failure,
    notify_manual_confirmation,
)

JST = ZoneInfo("Asia/Tokyo")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()

    config = load_config(args.config)
    priority_config = load_config("court_priority.yaml")

    dates = config["dates"]
    facilities = set(config["facilities"])
    time_slots = set(config["time_slots"])
    people = config["people"]

    # SQLite初期化
    init_state()

    # 新しく空いた候補を蓄積
    new_candidates = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            # ==========================================
            # 1. 空き状況の検索とSQLite更新
            # ==========================================

            for target_date in dates:
                print(f"\n検索日: {target_date}")

                results = check_availability(
                    browser,
                    target_date,
                    facilities,
                    time_slots,
                )

                print(f"空き件数: {len(results)}")

                newly_available, disappeared = update_availability(
                    target_date,
                    results,
                )

                for item in newly_available:
                    new_candidates.append({
                        "date": item[0],
                        "facility": item[1],
                        "court": item[2],
                        "time": item[3],
                    })

                print(f"新しい空き: {len(newly_available)}件")
                print(f"空き消失: {len(disappeared)}件")

            cleanup_old_states()

            if not new_candidates:
                print("新しい空きはありません")
                return

            # ==========================================
            # 2. 新しい空きを通知
            # ==========================================

            notify_new_availability(new_candidates)

            # ==========================================
            # 3. 優先順位で並べ替え
            # ==========================================

            candidates = priority.sort_candidates(
                new_candidates,
                priority_config,
            )

            today = datetime.now(JST).date()

            auto_candidates = []
            manual_candidates = []

            for item in candidates:
                target = date.fromisoformat(item["date"])
                days_until = (target - today).days

                if days_until >= 7:
                    auto_candidates.append(item)
                else:
                    manual_candidates.append(item)

            print(f"\n自動予約候補: {len(auto_candidates)}")
            print(f"手動確認候補: {len(manual_candidates)}")

            notify_manual_confirmation(manual_candidates)

            # ==========================================
            # 4. 日付ごとに自動予約
            # ==========================================

            if not auto_candidates:
                return

            page = browser.new_page()
            login(page)

            # 日付ごとに候補をグループ化
            candidates_by_date = defaultdict(list)

            for item in auto_candidates:
                candidates_by_date[item["date"]].append(item)

            for target_date, daily_candidates in candidates_by_date.items():

                print(f"\n===== {target_date} の予約 =====")

                # この日付ですでに予約成功したら次の日へ
                for candidate in daily_candidates:

                    reservation_candidate = {
                        **candidate,
                        "time_slots": [candidate["time"]],
                        "people": people,
                    }

                    print("予約を試行:", reservation_candidate)

                    success = reserve_court(
                        page,
                        reservation_candidate,
                    )

                    if success:
                        print(f"{target_date}: 予約成功")
                        notify_reservation_success(candidate)

                        # この日はもう予約しない
                        break

                    print("空きがなくなっていました")
                    notify_reservation_failure(candidate)

        finally:
            browser.close()


if __name__ == "__main__":
    main()