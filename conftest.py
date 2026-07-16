import glob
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
    """При падении теста (в фазе setup или call) прикладывает к отчёту URL и
    скриншот страницы на момент падения — чтобы разбирать по картинке, а не
    только по логу. Полный трейсбек pytest/allure добавляет в отчёт сам.

    Всё обёрнуто в try/except: если контекст уже закрыт и снять скриншот
    нельзя — не маскируем исходную ошибку теста ошибкой из хука."""
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.when in ("setup", "call"):
        page = item.funcargs.get("page")
        if page is not None:
            try:
                allure.attach(
                    page.url,
                    name="URL на момент падения",
                    attachment_type=allure.attachment_type.TEXT,
                )
                allure.attach(
                    page.screenshot(full_page=True),
                    name="Скриншот на момент падения",
                    attachment_type=allure.attachment_type.PNG,
                )
            except Exception:
                pass


def pytest_sessionfinish(session, exitstatus):
    """После прогона тестов автоматически собирает Allure-отчёт и открывает
    его в браузере — не нужно запускать `allure generate`/`allure open`
    отдельными командами. Пропускается, если Allure CLI не установлен или
    результатов нет (например, тесты не собрались)."""
    if shutil.which("allure") is None:
        return
    if not glob.glob("allure-results/*-result.json"):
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
