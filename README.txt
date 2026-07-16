Test assignment: QA Automation Engineer (AppFollow)
====================================================

Automation of one critical scenario on the AppFollow "My apps & competitors"
page (watch.appfollow.io/apps/) using Playwright and Python.

CRITICAL SCENARIO: adding an app (happy path)
----------------------------------------------
+ Add app -> search by name -> pick a country -> add the found result ->
verify the app appears in the "My apps" list.

Adding an app is the only entry point into the rest of the product: reviews,
ASO, keywords are all unavailable without at least one linked app, so a
regression here blocks the entire product for a new user.

PROJECT STRUCTURE
-----------------
  config/            test constants (URL, workspace, app, country)
  helpers/           scenario helper functions and report attachments
  tests/             the test itself
  conftest.py        login/session fixtures, screenshot on failure,
                     automatic Allure report build and open
  pytest.ini         pytest settings (writing results to allure-results)
  requirements.txt   dependencies with pinned versions
  .env.example       template for the account credentials file
  allure-report/     pre-generated HTML report from a passing run

SETUP
-----
Requires Python 3.12+ (developed and tested on 3.14).

  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/playwright install chromium

The Allure CLI is needed for the automatic report generation/opening (the step
is simply skipped if it's missing):

  brew install allure            # macOS
  # or see https://allurereport.org/docs/install/

CREDENTIALS (required, fill in before running)
-----------------------------------------------
The test logs into AppFollow with a real account. Copy the template to .env
and fill in the email and password in the marked fields:

  cp .env.example .env

Then open .env and fill in:

  APPFOLLOW_EMAIL=          <-- your AppFollow account email here
  APPFOLLOW_PASSWORD=       <-- your password here

Any free AppFollow account works (sign up at appfollow.io).

SECURITY NOTE: the .env file is in .gitignore and is not part of the repo. Do
NOT put a real password directly into README, .env.example or any other
committed file — the repository is public and the password would leak. If you
need to give a reviewer a working account, send the credentials in a separate
message (not in the repository code).

RUN
---
  .venv/bin/pytest tests/test_add_app.py -v

The browser runs headless (no visible window) during the test.

The Allure report is built and opened in the browser automatically after the
run — no need to call `allure generate`/`allure open` separately (wired up via
pytest.ini and the pytest_sessionfinish hook in conftest.py; requires the
Allure CLI installed, otherwise this step is just skipped). A screenshot of the
page is attached to the report at every scenario step, plus an extra screenshot
at the point of failure if the test fails.

A pre-generated report from a passing run is already committed under
allure-report/ — open allure-report/index.html in a browser, or run
"allure open allure-report" from the project root.

WHAT THE TEST COVERS
--------------------
- Login through the UI happens once per run (storage_state; session cookies are
  never saved into the repo), not before each individual test.
- Before adding, the test brings the account into an addable state: it deletes
  Claude if it's already added (otherwise its search result shows "Link App
  Store Connect" instead of "Add app"), and frees a slot if the Free-plan limit
  is reached (2 apps total across all platforms). Because of this the test is
  idempotent and works correctly from any initial account state — empty, Claude
  already added, or at the limit.
- The app is added through the real search/select UI flow (not a shortcut),
  asserting both the "App added!" toast and that the app actually shows up in
  the "My apps" list.
- Two real sources of flakiness found while stabilizing the test are handled
  (not locator issues): the search results list is virtualized, so the DOM
  order of "Add app" buttons is unreliable and picking by position could add
  the wrong app; and each result source (App Store/Google Play/...) loads
  independently and can stall on a skeleton placeholder, so the test re-submits
  the search with a full reload instead of trusting a single wait.
- The report is produced automatically (generated and opened on its own after
  the run) with a screenshot at every scenario step as visual proof of passing,
  plus a separate screenshot on failure.

WHAT I'D ADD WITH MORE TIME
---------------------------
- A negative/edge case: trying to add a 3rd app while already at the Free-plan
  limit, asserting the correct upsell/blocking behavior instead of a silent
  failure.
- A case for the card's delete icon buttons — in the current markup they have
  no aria-label/title/data-testid, so the test selects the delete button by
  position; it would be worth filing that with AppFollow (or re-checking) if the
  icon order ever changes.
- Runs across multiple browsers (Firefox/WebKit) and CI wiring (GitHub Actions)
  with automatic Allure report publishing.
- Parallelization — not worth it for a single test, relevant once the scenario
  set grows.
