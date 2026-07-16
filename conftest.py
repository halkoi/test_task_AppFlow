import os

import pytest
from dotenv import load_dotenv
from playwright.sync_api import Page

load_dotenv()

BASE_URL = "https://watch.appfollow.io"


@pytest.fixture(scope="session")
def storage_state_path(tmp_path_factory, browser):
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
