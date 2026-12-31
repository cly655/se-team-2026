"""使用 Playwright + 本机 Chrome 截取系统界面，供实验报告使用。"""
import os

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5000"
OUT = os.path.join(os.path.dirname(__file__), "screenshots")
os.makedirs(OUT, exist_ok=True)


def shot(page, name):
    page.wait_for_load_state("networkidle")
    page.screenshot(path=os.path.join(OUT, name), full_page=True)
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(
        viewport={"width": 1440, "height": 1000}, device_scale_factor=1
    )
    page = context.new_page()

    page.goto(f"{BASE}/auth/login")
    shot(page, "01-login.png")
    page.fill("#username", "2024102099")
    page.fill("#password", "Student@123")
    page.click("button[type=submit]")
    shot(page, "02-home.png")

    page.goto(f"{BASE}/scenarios")
    shot(page, "03-scenarios.png")

    page.goto(f"{BASE}/scenarios/1")
    shot(page, "04-scenario-detail.png")

    page.get_by_role("button", name="开始训练").click()
    shot(page, "05-training.png")

    page.get_by_role("button", name="不理会，并向群管理员举报该消息").click()
    shot(page, "06-result.png")

    page.goto(f"{BASE}/stats")
    shot(page, "07-stats.png")

    page.goto(f"{BASE}/knowledge")
    shot(page, "08-knowledge.png")

    page.goto(f"{BASE}/auth/logout")
    page.goto(f"{BASE}/auth/login")
    page.fill("#username", "admin")
    page.fill("#password", "Admin@123")
    page.click("button[type=submit]")
    shot(page, "09-admin-dashboard.png")

    page.goto(f"{BASE}/admin/scenarios")
    shot(page, "10-admin-scenarios.png")

    context.close()
    browser.close()

print("all screenshots done")
