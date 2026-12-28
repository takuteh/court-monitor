import os
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

URL = "https://chouseisan.com/"

USER_ID = os.environ.get("RESERVATION_USER_ID")
PASSWORD = os.environ.get("RESERVATION_PASSWORD")


def main(page):
    # ログイン処理
    page.goto(URL, wait_until="domcontentloaded")

    page.get_by_role("link", name="会員登録 / ログイン").click()

    page.locator("h1").filter(has_text="ログイン").wait_for()

    page.locator('input[name="email"]').fill(USER_ID)
    page.locator('input[name="password"]').fill(PASSWORD)

    page.locator('input[value="ログイン"]').click()

    page.get_by_text(
        "takutehさんのマイページ"
    ).wait_for()

    print("ログイン成功")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        main(page)

        browser.close()
