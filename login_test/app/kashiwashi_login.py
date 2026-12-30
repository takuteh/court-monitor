import os
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

URL = "https://shisetsu-reservation.city.kashiwa.lg.jp/index.php"

USER_ID = os.environ.get("RESERVATION_USER_ID")
PASSWORD = os.environ.get("RESERVATION_PASSWORD")


def main(page):
    # ログイン処理
    page.goto(URL, wait_until="domcontentloaded")

    page.locator('img[alt="マイページ"]').click()

    page.get_by_text(
        "IDとパスワードを入力してください。"
    ).wait_for()

    page.locator('input[name="UserIdText"]').fill(USER_ID)
    page.locator('input[name="PasswordText"]').fill(PASSWORD)

    page.locator('input[name="loginBtn"]').click()

    page.get_by_text(
        "ご利用になるメニューを選択してください。"
    ).wait_for()

    print("ログイン成功")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        main(page)

        browser.close()