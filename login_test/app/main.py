
import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo
from collections import defaultdict

from playwright.sync_api import sync_playwright

from config import load_config
from search import check_availability
from login import main as login
from reserve import reserve_court
from reservation_list import get_reservations
import priority

from notify import (
    send_slack,
    notify_new_availability,
    notify_reservation_success,
    notify_reservation_failure,
    notify_manual_confirmation,
)

from state import (
    init_state,
    update_availability,
    cleanup_old_states,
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

    init_state()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            # ==================================================
            # 1. 空き状況を検索
            # ==================================================

            results = []

            for target_date in dates:
                print(f"\n検索日: {target_date}")

                items = check_availability(
                    browser,
                    target_date,
                    facilities,
                    time_slots,
                )

                print(f"空き件数: {len(items)}")

                newly_available, disappeared = update_availability(
                    target_date,
                    items,
                )

                print(f"新しい空き: {len(newly_available)}件")
                print(f"空き消失: {len(disappeared)}件")

                results.extend([
                    {
                        "date": item[0],
                        "facility": item[1],
                        "court": item[2],
                        "time": item[3],
                    }
                    for item in newly_available
                ])

            cleanup_old_states()

            # ==================================================
            # 2. 新しい空き状況を通知
            # ==================================================

            notify_new_availability(results)

            # ==================================================
            # 3. 優先順位で並べ替え
            # ==================================================

            candidates = priority.sort_candidates(
                results,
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

            print("\n自動予約候補:", len(auto_candidates))
            print("手動確認候補:", len(manual_candidates))

            # ==================================================
            # 4. 7日以内の候補はSlackで確認
            # ==================================================

            notify_manual_confirmation(manual_candidates)

            if not auto_candidates:
                print("自動予約対象はありません")
                return

            # ==================================================
            # 5. ログインして予約一覧を取得
            # ==================================================

            reservation_page = browser.new_page()

            try:
                login(reservation_page)
                reservations = get_reservations(reservation_page)
            finally:
                reservation_page.close()

            reserved_dates = {
                item["date"]
                for item in reservations
                if item["date"] is not None
            }

            print("\n予約済みの日付:")
            for reserved_date in sorted(reserved_dates):
                print(reserved_date)

            # ==================================================
            # 6. 候補を日付ごとにグループ化
            # ==================================================

            candidates_by_date = defaultdict(list)

            for item in auto_candidates:
                candidates_by_date[item["date"]].append(item)

            # ==================================================
            # 7. 自動予約
            # ==================================================

            for target_date, daily_candidates in candidates_by_date.items():

                print(f"\n===== {target_date} の予約 =====")

                if target_date in reserved_dates:
                    print("すでに予約があるためスキップ")
                    continue

                for candidate in daily_candidates:

                    reservation_candidate = {
                        **candidate,
                        "time_slots": [candidate["time"]],
                        "people": people,
                    }

                    print("予約を試行:", reservation_candidate)

                    # 候補ごとに新しいページを作成
                    reservation_page = browser.new_page()

                    try:
                        login(reservation_page)

                        success = reserve_court(
                            reservation_page,
                            reservation_candidate,
                        )

                        if success:
                            print(f"{target_date}: 予約成功")
                            notify_reservation_success(candidate)
                            #調整さんに追加
                            #LINEに通知、新しくコートが予約できました。回答期限は日です。
                            message = (
                                "新しいコートを予約しました、予定を入力してください\n"
                                f"** ⚠回答期限： **\n"
                                f"日付: {candidate['date']}\n"
                                f"施設: {candidate['facility']}\n"
                                f"コート: {candidate['court']}\n"
                                f"時間: {candidate['time']}\n"
                                "\n"
                                "https://chouseisan.com/s?h=deb44c823c2a428b9683ad8fccc046e7"
                            )
                            send_slack(message)
                            reserved_dates.add(target_date)
                            break

                        print("空きがなくなっていました")
                        notify_reservation_failure(candidate)

                    except Exception:
                        print("予約処理でエラーが発生しました")
                        raise

        finally:
            browser.close()


if __name__ == "__main__":
    while True:
        main()
