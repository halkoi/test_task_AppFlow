"""Helper functions for the add-app scenario on the "My apps & competitors"
page (kept out of the test body itself)."""

import time

from playwright.sync_api import Page, expect

from config.settings import APP_NAME, COUNTRY, SEARCH_TERM


def my_apps_card(page: Page):
    """Card of a specific already-added app in the "My apps" list."""
    return page.locator("section").filter(has_text=f"App Store{APP_NAME}")


def header_add_app_button(page: Page):
    """The "+ Add app" button in the page header. Scoping to page-header is
    required: on an empty account a second "Add app" button appears in an
    empty-state section, and without the scope we get a strict mode violation.
    """
    return page.get_by_test_id("page-header").get_by_role("button", name="Add app")


def search_app(page: Page) -> None:
    """Fill in the search form on the "Add new" page and submit it. Assumes we
    are already on the /app/add page."""
    page.get_by_role("textbox", name="Enter app name, developer, or").fill(SEARCH_TERM)
    page.get_by_role("button", name="Country").click()
    # Both the country filter input ("Search" placeholder, also used by the left
    # sidebar) and the country option are scoped to the open dialog: on the
    # reload-retry path the country is already selected, so the Country trigger
    # button itself shows "Poland" and an unscoped text match would hit it too
    # (strict mode violation).
    dialog = page.get_by_role("dialog")
    dialog.get_by_placeholder("Search").fill(COUNTRY)
    dialog.get_by_text(COUNTRY, exact=True).click()
    page.get_by_role("button", name="Search").click()


def find_app_store_card(page: Page, timeout_ms: int = 4000):
    """A single attempt to find the specific, fully-rendered App Store card for
    APP_NAME among the search results. Never raises — returns None if the card
    hasn't appeared within timeout_ms; the caller decides whether to retry.

    The results list is virtualized (virtuoso), so DOM order doesn't reliably
    match visual order — `.first`/`.nth()` on an unscoped "Add app" button is
    non-deterministic and can add the wrong app. The same text/button filter
    chain below also matches the outer wrapper of the whole "Results for App
    Store" block (it "contains" this text and a matching button too, just
    alongside every other card), and which one ends up first/last in document
    order isn't stable, so `.first`/`.last` both flake here as well. Instead of
    guessing at order, the card is picked by a structural fact only the real
    card satisfies: exactly one "Add app" button (the wrapper has 50+).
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


def open_app_store_result(page: Page, attempts: int = 4, timeout_ms: int = 12000):
    """Fill in the search form, wait for the target app's card to appear in the
    App Store results and return it.

    Resilient to the App Store block sometimes stalling on skeleton
    placeholders while the other sources have already rendered (a real
    backend/rendering quirk of the product, not a locator problem). Each attempt
    gives it up to timeout_ms to render (find_app_store_card returns as soon as
    the card appears, so a generous timeout doesn't slow down normal runs); if
    it still hasn't, we reload and redo the search — re-clicking "Search" with
    identical params doesn't force a refetch, only a reload does.

    Raises AssertionError with a clear message if the card never appears after
    all attempts."""
    for attempt in range(attempts):
        if attempt > 0:
            page.reload()
        search_app(page)
        card = find_app_store_card(page, timeout_ms=timeout_ms)
        if card is not None:
            return card
    raise AssertionError(
        f"Card '{APP_NAME}' never appeared in the App Store results "
        f"after searching '{SEARCH_TERM}' (country {COUNTRY}) and {attempts} attempts with reload. "
        f"Current URL: {page.url}"
    )


def delete_card(card) -> None:
    page = card.page
    # The card's icon buttons (star / copy / delete) have no aria-label, title
    # or data-testid (verified live via devtools) — there simply is no semantic
    # anchor in the markup, so the positional index here is a deliberate choice,
    # not an oversight.
    card.get_by_role("button").nth(2).click()
    page.get_by_role("button", name="Yes").click()
    expect(page.get_by_text("App removed!")).to_be_visible()


def prepare_account_for_add(page: Page) -> None:
    """Bring the account into a state from which Claude can be added as a new
    app (makes the test idempotent and rerunnable):

    1. If Claude is already added — delete it. Otherwise its search result would
       show a "Link App Store Connect" button instead of "Add app" and it can't
       be re-added. (Counting cards is not enough here: Claude may be the only
       app and still already be added.)
    2. If the account is still at the Free-plan limit afterwards (2 apps total
       across all platforms — from AppFollow's tooltip: "1 application on both
       App Store and Google Play... counts as 2 apps") — delete an extra card to
       free a slot. The platform-independent marker of any added card is its
       "Keywords"/"Integrations" links.

    Readiness of the list is detected via the "+ Add app" button + networkidle,
    not by a card appearing: an empty account has no cards, so waiting for a
    card would time out.
    """
    header_add_app_button(page).wait_for(state="visible")
    page.wait_for_load_state("networkidle")

    already_added = my_apps_card(page)
    if already_added.count() > 0:
        delete_card(already_added.first)

    cards = page.locator("section").filter(has_text="Keywords").filter(has_text="Integrations")
    while cards.count() >= 2:
        delete_card(cards.nth(cards.count() - 1))
