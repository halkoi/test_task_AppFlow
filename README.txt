AppFollow QA Automation Test Assignment
========================================

Playwright + Python automation for one critical scenario on the AppFollow
"My apps & competitors" page (watch.appfollow.io/apps/).

CRITICAL SCENARIO: adding an app (happy path)
----------------------------------------------
+ Add app -> search by name -> pick a country -> add the matching result ->
confirm it appears in the "My apps" list.

Adding an app is the only entry point into the rest of the product -
reviews, ASO, keywords are all unreachable without at least one app linked,
so a regression here blocks the entire product for a new user.

SETUP
-----
Requires Python 3.12+ (developed and tested on 3.14).

  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/playwright install chromium

Create a .env file in the project root (not committed) with credentials for
an AppFollow account:

  APPFOLLOW_EMAIL=your_email@example.com
  APPFOLLOW_PASSWORD=your_password

RUN
---
  .venv/bin/pytest tests/test_add_app.py -v

With an Allure report:

  .venv/bin/pytest tests/test_add_app.py --alluredir=allure-results --clean-alluredir
  allure generate allure-results -o allure-report --clean
  allure open allure-report

A pre-generated report from a passing run is committed under allure-report/
- open allure-report/index.html in a browser, or run
"allure open allure-report" from the project root.

WHAT'S COVERED
--------------
- Logs in once per test session via storage_state (session cookies, never
  persisted to disk/repo) instead of re-submitting the login form per test.
- Before adding, checks how many apps already exist and frees a slot if the
  account is at the Free-plan limit (2 apps total across all platforms) -
  makes the test idempotent and safely rerunnable, instead of only working
  once.
- Adds the app via the actual search/select UI flow (not a shortcut), and
  asserts both the "App added!" confirmation and that the app shows up back
  in the "My apps" list afterward.
- Handles two real flakiness sources found while stabilizing the test (not
  locator issues): the search-results list is virtualized, so DOM order of
  "Add app" buttons is unreliable and picking by position could add the
  wrong app; and each result source (App Store/Google Play/...) loads
  independently and can stall on a skeleton placeholder, so the test retries
  with a full reload rather than trusting a single wait.

WHAT I'D ADD WITH MORE TIME
----------------------------
- A negative/edge case: attempting to add a 3rd app while already at the
  Free-plan limit, and asserting the correct upsell/blocking behavior
  instead of a silent failure.
- A case for the delete icon buttons on a card - they have no
  aria-label/title/data-testid in the current markup, so the test currently
  selects the delete button by position; flagging that with AppFollow (or
  re-testing) would be worth it if the icon order ever changes.
- Cross-browser runs (Firefox/WebKit) and CI wiring (GitHub Actions) with
  automatic Allure publishing.
- Parallelizing across a small suite once more scenarios exist - not worth
  it for a single test.
