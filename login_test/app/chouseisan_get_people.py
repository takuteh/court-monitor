import os

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from login import main as login, URL

def main():

    load_dotenv()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            login(page)

            page.get_by_role("heading", name="県柏テニス部").click()
            page.get_by_text(
                "県柏テニス部"
            ).wait_for()

            rows = page.locator("#nittei tr:not(.comment)")
            
            for i in range(1, rows.count()):
                row = rows.nth(i)

                # 日程
                date = row.locator("td").nth(0).inner_text()

                # ○の人数
                ok_count_text = row.locator("td").nth(1).inner_text()
                ok_count = int(ok_count_text.replace("人", "").strip())

                print(date, ok_count)

                if ok_count <= 3:
                    print(f"通知対象: {date}（○ {ok_count}人）")
                    
            page.screenshot(path="/app/screenshot.png", full_page=True)
        finally:
            browser.close()


if __name__ == "__main__":

    main()