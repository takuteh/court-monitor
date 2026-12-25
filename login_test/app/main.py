import argparse

from playwright.sync_api import sync_playwright

from config import load_config
from search import check_availability
import priority

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        default="config.yaml",
    )

    args = parser.parse_args()

    config = load_config(args.config)
    priority_config = load_config("court_priority.yaml")
    
    dates = config["dates"]
    facilities = set(config["facilities"])
    time_slots = set(config["time_slots"])

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            for target_date in dates:

                print("\n" + "=" * 60)
                print(f"検索日: {target_date}")
                print("=" * 60)

                results = check_availability(
                    browser,
                    target_date,
                    facilities,
                    time_slots,
                )

                if not results:
                    print("空きはありません")
                    continue
                
                best_candidate = priority.select_best_candidate(results, priority_config)
                print(best_candidate)
                for item in results:
                    print(
                        f"{item['date']} | "
                        f"{item['facility']} | "
                        f"{item['court']} | "
                        f"{item['time']}"
                    )

                print("-" * 60)
                print(f"合計: {len(results)}件")

        finally:
            browser.close()


if __name__ == "__main__":
    main()