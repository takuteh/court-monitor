import argparse
import time
import os

from datetime import date, datetime
from zoneinfo import ZoneInfo
from collections import defaultdict

from playwright.sync_api import sync_playwright

from config import load_config
from search import check_availability
from kashiwashi_login import main as login
from reserve import reserve_court
from reservation_list import get_reservations
import calculate_court_priority

from notify import (
    send_line,
    send_slack,
    notify_new_availability,
    notify_reservation_success,
    notify_reservation_failure,
    notify_manual_confirmation,
    notify_chouseisan_update,
)

from state_manager import (
    init_state,
    update_availability,
    cleanup_old_states,
)

from chouseisan_add_schedule import main as create_chouseisan_candidate
from datetime import date, timedelta

JST = ZoneInfo("Asia/Tokyo")

# ==================================================
# 設定
# ==================================================

TEST_MODE = True
INTERVAL = 300  # 5分
CHOUSEISAN_URL = os.environ.get("CHOUSEISAN_URL")

# ==================================================
# 調整さん登録テスト
# ==================================================

def test_chouseisan():

    # テスト用candidate
    candidate = {
        "cancel_date": "2027-01-10",
        "date": "2027-01-17",
        "facility": "富勢運動場",
        "court": "庭球場人工芝4面",
        "time": "15:00-17:00",
    }

    print("調整さん登録テスト:", candidate)

    # 調整さんに実際に登録
    create_chouseisan_candidate(candidate)
    
    is_test = True
    notify_chouseisan_update(candidate,is_test)


# ==================================================
# 通常運用
# ==================================================

def calculate_cancel_date(reservation_date):
    target = date.fromisoformat(reservation_date)
    cancel_date = target - timedelta(days=7)

    if cancel_date <= datetime.now(JST).date():
        return None

    return cancel_date.isoformat()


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

            current_available = []
            newly_available = []

            for target_date in dates:

                print(f"\n検索日: {target_date}")

                items = check_availability(
                    browser,
                    target_date,
                    facilities,
                    time_slots,
                )

                print(f"空き件数: {len(items)}")

                # 現在空いている全コートを保存
                current_available.extend([
                    {
                        "date": item[0],
                        "facility": item[1],
                        "court": item[2],
                        "time": item[3],
                    }
                    for item in items
                ])
                
                # SQLiteと比較して新しい空きを検出
                new_items, disappeared = update_availability(
                    target_date,
                    items,
                )

                print(f"新しい空き: {len(new_items)}件")
                print(f"空き消失: {len(disappeared)}件")

                newly_available.extend([
                    {
                        "date": item[0],
                        "facility": item[1],
                        "court": item[2],
                        "time": item[3],
                    }
                    for item in new_items
                ])

            cleanup_old_states()

            # ==================================================
            # 2. 新しい空き状況を通知
            # ==================================================

            notify_new_availability(newly_available)

            # ==================================================
            # 3. 優先順位で並べ替え
            # ==================================================

            candidates = priority.sort_candidates(
                current_available,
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

                    reservation_page = browser.new_page()

                    try:
                        login(reservation_page)

                        success = reserve_court(
                            reservation_page,
                            reservation_candidate,
                        )

                        if success:

                            print(f"{target_date}: 予約成功")
                            
                            reservation_record = {
                                **candidate,
                                "cancel_date": calculate_cancel_date(candidate["date"]),
                            }

                            notify_reservation_success(reservation_record)

                            # ==================================================
                            # 8. 調整さんに候補を追加
                            # ==================================================

                            create_chouseisan_candidate(reservation_record)

                            # ==================================================
                            # 9. LINE通知
                            # ==================================================
                            is_test = False
                            notify_chouseisan_update(reservation_record,is_test)

                            reserved_dates.add(target_date)
                            break

                        print("空きがなくなっていました")
                        notify_reservation_failure(candidate)

                    except Exception as e:

                        print(f"予約処理でエラーが発生しました: {e}")
                        raise

                    finally:
                        reservation_page.close()

        finally:
            browser.close()


# ==================================================
# メイン処理
# ==================================================

if __name__ == "__main__":

    if TEST_MODE:

        print("===== 調整さん登録テスト =====")
        test_chouseisan()

    else:

        print("===== 通常運用モード =====")

        while True:

            try:
                main()

            except Exception as e:
                print(f"処理中にエラーが発生しました: {e}")

            print(f"{INTERVAL}秒後に再実行します...")
            time.sleep(INTERVAL)