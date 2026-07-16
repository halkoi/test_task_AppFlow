"""Utilities for attaching screenshots to the Allure report."""

import allure
from playwright.sync_api import Page


def attach_screenshot(page: Page, name: str) -> None:
    allure.attach(page.screenshot(), name=name, attachment_type=allure.attachment_type.PNG)
