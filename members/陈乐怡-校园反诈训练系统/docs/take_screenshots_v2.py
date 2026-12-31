"""v2 界面截图：覆盖新增的背景、测验、成就、排行、证书、后台公告等页面。"""
import os
import sqlite3

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "screenshots")
DB = os.path.join(ROOT, "instance", "antifraud.sqlite3")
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

    page.goto(f"{BASE}/training/history")
    shot(page, "11-history.png")

    page.goto(f"{BASE}/review")
    shot(page, "12-review.png")

    page.goto(f"{BASE}/achievements")
    shot(page, "13-achievements.png")

    page.goto(f"{BASE}/leaderboard")
    shot(page, "14-leaderboard.png")

    page.goto(f"{BASE}/favorites")
    shot(page, "15-favorites.png")

    page.goto(f"{BASE}/certificate")
    shot(page, "16-certificate.png")

    page.goto(f"{BASE}/quiz")
    ids = page.locator('input[name="question_id"]').evaluate_all(
        "els => els.map(e => e.value)"
    )
    conn = sqlite3.connect(DB)
    for question_id in ids:
        answer = conn.execute(
            "SELECT answer FROM quiz_questions WHERE id = ?", (question_id,)
        ).fetchone()[0]
        page.check(f'input[name="q_{question_id}"][value="{answer}"]')
    conn.close()
    shot(page, "17-quiz.png")
    page.get_by_role("button", name="提交答卷").click()
    shot(page, "18-quiz-result.png")

    page.goto(f"{BASE}/auth/logout")
    page.goto(f"{BASE}/auth/login")
    page.fill("#username", "admin")
    page.fill("#password", "Admin@123")
    page.click("button[type=submit]")
    shot(page, "09-admin-dashboard.png")

    page.goto(f"{BASE}/admin/scenarios")
    shot(page, "10-admin-scenarios.png")
    page.goto(f"{BASE}/admin/announcements")
    shot(page, "19-admin-announcements.png")
    page.goto(f"{BASE}/admin/reviews")
    shot(page, "20-admin-reviews.png")

    context.close()
    browser.close()

print("all screenshots done")
