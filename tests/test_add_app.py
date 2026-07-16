import allure
from playwright.sync_api import Page, expect

from config.settings import APP_NAME, BASE_URL, COUNTRY, WORKSPACE
from helpers.app_actions import (
    header_add_app_button,
    my_apps_card,
    open_app_store_result,
    prepare_account_for_add,
)
from helpers.reporting import attach_screenshot


@allure.severity(allure.severity_level.CRITICAL)
@allure.feature("My apps & competitors")
@allure.title("Add an app from search results and verify it appears in My apps")
def test_add_app_happy_path(page: Page) -> None:
    """Adding an app is the only entry point into the rest of the product
    (reviews, ASO, keywords are all unavailable without a linked app), so a
    regression here blocks the entire product for a new user.
    """
    with allure.step("Open My apps and prepare the account (delete Claude / free a slot)"):
        # Navigating to the workspace immediately redirects to the apps list
        # (?appType=apps...), so a separate "My apps" click isn't needed.
        page.goto(f"{BASE_URL}/apps/{WORKSPACE}")
        prepare_account_for_add(page)
        attach_screenshot(page, "My apps before adding")

    with allure.step(f"Search for '{APP_NAME}' in the App Store results (country {COUNTRY})"):
        # + Add app -> the /app/add page. open_app_store_result fills in the
        # form, waits for the card to actually render (not a skeleton
        # placeholder) and returns it — so the screenshot below is taken with
        # results already loaded.
        header_add_app_button(page).click()
        result_card = open_app_store_result(page)
        attach_screenshot(page, "Search results — card found")

    with allure.step(f"Add '{APP_NAME}' and wait for the 'App added!' confirmation"):
        result_card.get_by_role("button", name="Add app").click()
        expect(
            page.get_by_text("App added!"),
            "No 'App added!' confirmation appeared after clicking 'Add app'",
        ).to_be_visible()
        attach_screenshot(page, "'App added!' confirmation")

    with allure.step("Verify the app now appears in the My apps list"):
        page.get_by_role("link", name="My apps & competitors").click()
        expect(
            my_apps_card(page),
            f"App '{APP_NAME}' not found in the My apps list after adding",
        ).to_be_visible()
        attach_screenshot(page, "My apps after adding")
