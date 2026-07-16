import os

import pytest
from dotenv import load_dotenv
from playwright.sync_api import Page

from config.settings import BASE_URL

load_dotenv()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    # Браузер всегда запускается видимым окном, чтобы прогон было видно
    # вживую, а не только по логам/отчёту.
    return {**browser_type_launch_args, "headless": False}


@pytest.fixture(scope="session")
def storage_state_path(tmp_path_factory, browser):
    """Логинится через UI один раз за весь прогон тестов и сохраняет
    состояние сессии во временный файл вне репозитория (никогда не
    коммитится) — тесты стартуют уже залогиненными, без формы логина
    в каждом отдельном тесте."""
    state_path = tmp_path_factory.mktemp("auth") / "state.json"
    context = browser.new_context()
    page = context.new_page()
    page.goto(f"{BASE_URL}/login")
    page.get_by_role("textbox", name="Your work email").fill(os.environ["APPFOLLOW_EMAIL"])
    page.get_by_role("textbox", name="Password").fill(os.environ["APPFOLLOW_PASSWORD"])
    page.get_by_role("button", name="Log in with email").click()
    page.get_by_role("link", name="My apps").wait_for()
    context.storage_state(path=state_path)
    context.close()
    return state_path


@pytest.fixture
def page(browser, storage_state_path) -> Page:
    context = browser.new_context(storage_state=storage_state_path)
    pg = context.new_page()
    yield pg
    context.close()
