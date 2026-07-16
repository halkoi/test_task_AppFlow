import os
import shutil
import subprocess

import allure
import pytest
from dotenv import load_dotenv
from playwright.sync_api import Page

from config.settings import BASE_URL

load_dotenv()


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


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """При падении теста прикладывает скриншот текущего состояния страницы
    к Allure-отчёту — для отладки без необходимости пересматривать лог."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page")
        if page is not None:
            allure.attach(
                page.screenshot(),
                name="Скриншот на момент падения",
                attachment_type=allure.attachment_type.PNG,
            )


def pytest_sessionfinish(session, exitstatus):
    """После прогона тестов автоматически собирает Allure-отчёт и открывает
    его в браузере — не нужно запускать `allure generate`/`allure open`
    отдельными командами."""
    if shutil.which("allure") is None:
        return
    subprocess.run(
        ["allure", "generate", "allure-results", "-o", "allure-report", "--clean"],
        check=False,
    )
    subprocess.Popen(
        ["allure", "open", "allure-report"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
