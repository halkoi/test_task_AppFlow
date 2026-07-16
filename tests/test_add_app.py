import re
import time

import allure
from playwright.sync_api import Page, expect

BASE_URL = "https://watch.appfollow.io"
APP_NAME = "Claude by Anthropic"
SEARCH_TERM = "claude"
COUNTRY = "Poland"


def _my_apps_card(page: Page):
    """Card for a specific already-added app on the "My apps" list."""
    return page.locator("section").filter(has_text=f"App Store{APP_NAME}")


def _search_app(page: Page) -> None:
    """Fill in the "Add new" search form and submit it. Assumes it's already
    on the /app/add page."""
    page.get_by_role("textbox", name="Enter app name, developer, or").fill(SEARCH_TERM)
    page.get_by_role("button", name="Country").click()
    page.get_by_placeholder("Search").fill(COUNTRY)
    page.get_by_text(COUNTRY, exact=True).click()
    page.get_by_role("button", name="Search").click()


def _find_app_store_card(page: Page, timeout_ms: int = 4000):
    """One attempt at finding the specific, fully-rendered App Store card for
    APP_NAME among the search results. Returns None (never raises) if it
    isn't there within timeout_ms - the caller decides whether to retry.

    The results list is virtualized (virtuoso), so DOM order doesn't reliably
    match visual order - `.first`/`.nth()` on an unscoped "Add app" button
    locator is non-deterministic and can add the wrong app. The text/button
    filter chain below also matches the outer wrapper of the whole "Results
    for App Store" block (it "contains" this text and a matching button too,
    just alongside every other card), and which one ends up first/last in
    document order isn't stable, so `.first`/`.last` both flake here too.
    Instead of guessing at order, pick the match by a structural fact that
    only the real card satisfies: exactly one "Add app" button; the wrapper
    has 50+.
    """
    candidates = (
        page.locator("section")
        .filter(has_text="App Store")
        .filter(has_text=APP_NAME)
        .filter(has=page.get_by_role("button", name="Add app"))
    )
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        for card in candidates.all():
            if card.get_by_role("button", name="Add app").count() == 1:
                return card
        page.wait_for_timeout(200)
    return None


def _delete_card(card) -> None:
    page = card.page
    # Star / copy / delete icon buttons carry no aria-label, title or
    # data-testid (verified via devtools) - there's no semantic anchor
    # available, so this is a deliberate positional choice, not an oversight.
    card.get_by_role("button").nth(2).click()
    page.get_by_role("button", name="Yes").click()
    expect(page.get_by_text("App removed!")).to_be_visible()


def _free_up_app_slot(page: Page) -> None:
    """Free plan caps out at 2 apps *total across all platforms* (AppFollow's
    own limit tooltip: "1 application on both App Store and Google Play...
    counts as 2 apps"), so cleanup must count every card, not just App Store
    ones. "Keywords"/"Integrations" links are present on every added app's
    card regardless of platform.

    List is sorted "Added first" -> index 0 is the pre-existing baseline app;
    remove everything beyond it so there's always a free slot to add into.
    """
    cards = page.locator("section").filter(has_text="Keywords").filter(has_text="Integrations")
    cards.first.wait_for(state="visible")
    while cards.count() >= 2:
        _delete_card(cards.nth(cards.count() - 1))


@allure.severity(allure.severity_level.CRITICAL)
@allure.feature("My apps & competitors")
@allure.title("Add an app from search results and confirm it appears in My apps")
def test_add_app_happy_path(page: Page) -> None:
    """Adding an app is the only entry point into the rest of the product -
    reviews, ASO, keywords are all unreachable without at least one app
    linked, so a regression here blocks the entire product for a new user.
    """
    with allure.step("Open My apps and free up a slot if the app is already there"):
        page.goto(f"{BASE_URL}/apps/my-first-workspace")
        page.get_by_role("link", name=re.compile(r"^My apps")).click()
        _free_up_app_slot(page)

    with allure.step(f"Search for '{SEARCH_TERM}' in {COUNTRY}"):
        page.get_by_role("button", name="Add app").click()
        _search_app(page)

    with allure.step(f"Add '{APP_NAME}' from the App Store results"):
        # Each source (App Store/Google Play/Trustpilot/...) loads via its own
        # request and renders skeleton placeholders until it resolves - they
        # don't all finish together, and App Store has independently been
        # observed to sometimes stall indefinitely (confirmed via screenshots
        # showing App Store still skeleton-loading while every other source
        # had rendered - a real backend/rendering quirk, not a locator
        # problem). Re-clicking "Search" with identical params doesn't force
        # a refetch, so recovery is a full reload + redo the search.
        result_card = _find_app_store_card(page)
        for attempt in range(2):
            if result_card is not None:
                break
            page.reload()
            _search_app(page)
            result_card = _find_app_store_card(page, timeout_ms=8000)
        assert result_card is not None, f"'{APP_NAME}' never appeared in App Store results after retries"

        result_card.get_by_role("button", name="Add app").click()
        expect(page.get_by_text("App added!")).to_be_visible()

    with allure.step("Confirm the app now appears in My apps"):
        page.get_by_role("link", name="My apps & competitors").click()
        expect(_my_apps_card(page)).to_be_visible()
