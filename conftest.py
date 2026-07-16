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
    """Log in through the UI once per test run and save the session state to a
    temp file outside the repo (never committed) — tests start already logged
    in, without the login form in each individual test."""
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
    """On test failure (setup or call phase) attach the page URL and a
    screenshot at the moment of failure to the report — so it can be diagnosed
    from the picture, not only the log. The full traceback is added by
    pytest/allure itself.

    Everything is wrapped in try/except: if the context is already closed and a
    screenshot can't be taken, we don't mask the test's original error with an
    error from the hook."""
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.when in ("setup", "call"):
        page = item.funcargs.get("page")
        if page is not None:
            try:
                allure.attach(
                    page.url,
                    name="URL at failure",
                    attachment_type=allure.attachment_type.TEXT,
                )
                allure.attach(
                    page.screenshot(full_page=True),
                    name="Screenshot at failure",
                    attachment_type=allure.attachment_type.PNG,
                )
            except Exception:
                pass


def pytest_sessionfinish(session, exitstatus):
    """After the test run, automatically build the Allure report and open it in
    the browser — no need to run `allure generate`/`allure open` separately.
    Skipped if the Allure CLI isn't installed or there are no results (e.g. the
    tests didn't collect)."""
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
