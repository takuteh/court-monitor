
import sqlite3
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright
from config import load_config
from search import check_availability

DB_FILE = Path("data/state.sqlite3")


def init_state():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS availability (
                date TEXT NOT NULL,
                facility TEXT NOT NULL,
                court TEXT NOT NULL,
                time TEXT NOT NULL,
                PRIMARY KEY (date, facility, court, time)
            )
        """)


def update_availability(target_date, results):
    """
    指定日の空き状況を更新する。
    戻り値: (新しく空いた候補, 空きがなくなった候補)
    """
    new_items = {
        (
            item["date"],
            item["facility"],
            item["court"],
            item["time"],
        )
        for item in results
    }

    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            """
            SELECT date, facility, court, time
            FROM availability
            WHERE date = ?
            """,
            (target_date,),
        ).fetchall()

        old_items = set(rows)

        newly_available = new_items - old_items
        disappeared = old_items - new_items

        conn.execute(
            "DELETE FROM availability WHERE date = ?",
            (target_date,),
        )

        conn.executemany(
            """
            INSERT INTO availability (date, facility, court, time)
            VALUES (?, ?, ?, ?)
            """,
            list(new_items),
        )

    return newly_available, disappeared


def cleanup_old_states():
    today = date.today().isoformat()

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "DELETE FROM availability WHERE date < ?",
            (today,),
        )

def main(config_file="config.yaml"):
    config = load_config(config_file)

    dates = config["dates"]
    facilities = set(config["facilities"])
    time_slots = set(config["time_slots"])

    init_state()

    # 全日付の新しい空きを格納
    newly_available_all = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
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

                newly_available_all.extend(
                    [
                        {
                            "date": item[0],
                            "facility": item[1],
                            "court": item[2],
                            "time": item[3],
                        }
                        for item in newly_available
                    ]
                )

                for item in sorted(newly_available):
                    print("新しい空き:", item)

                for item in sorted(disappeared):
                    print("空き消失:", item)

            cleanup_old_states()

        finally:
            browser.close()

    return newly_available_all

if __name__ == "__main__":
    test=main()
    print(test)
