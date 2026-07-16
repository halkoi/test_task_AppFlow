import re

import allure
from playwright.sync_api import Page, expect

from config.settings import APP_NAME, BASE_URL, COUNTRY, SEARCH_TERM
from helpers.app_actions import find_app_store_card, free_up_app_slot, my_apps_card, search_app
from helpers.reporting import attach_screenshot


@allure.severity(allure.severity_level.CRITICAL)
@allure.feature("My apps & competitors")
@allure.title("Добавление приложения из результатов поиска и проверка, что оно появилось в My apps")
def test_add_app_happy_path(page: Page) -> None:
    """Добавление приложения — единственная точка входа во весь остальной
    функционал (reviews, ASO, keywords недоступны без привязанного
    приложения), поэтому регрессия здесь блокирует продукт целиком для
    нового пользователя.
    """
    with allure.step("Открыть My apps и освободить слот, если приложение уже добавлено"):
        page.goto(f"{BASE_URL}/apps/my-first-workspace")
        page.get_by_role("link", name=re.compile(r"^My apps")).click()
        free_up_app_slot(page)
        attach_screenshot(page, "My apps перед добавлением")

    with allure.step(f"Найти '{SEARCH_TERM}' в стране {COUNTRY}"):
        page.get_by_role("button", name="Add app").click()
        search_app(page)
        attach_screenshot(page, "Результаты поиска")

    with allure.step(f"Добавить '{APP_NAME}' из результатов App Store"):
        # Каждый источник результатов (App Store/Google Play/Trustpilot/...)
        # грузится своим запросом и показывает skeleton-плейсхолдеры до
        # готовности — они не синхронизированы, и App Store независимо
        # наблюдался как самый медленный (подтверждено скриншотами: App Store
        # всё ещё в состоянии загрузки, пока остальные источники уже
        # отрендерились — это реальная особенность бэкенда/рендеринга
        # продукта, а не проблема локатора). Повторный клик по "Search" с
        # теми же параметрами не форсирует новый запрос, поэтому для
        # восстановления нужен полный reload + заново пройти форму поиска.
        result_card = find_app_store_card(page)
        for attempt in range(2):
            if result_card is not None:
                break
            page.reload()
            search_app(page)
            result_card = find_app_store_card(page, timeout_ms=8000)
        assert result_card is not None, f"'{APP_NAME}' так и не появилось в результатах App Store после повторных попыток"

        result_card.get_by_role("button", name="Add app").click()
        expect(page.get_by_text("App added!")).to_be_visible()
        attach_screenshot(page, "Подтверждение 'App added!'")

    with allure.step("Проверить, что приложение появилось в My apps"):
        page.get_by_role("link", name="My apps & competitors").click()
        expect(my_apps_card(page)).to_be_visible()
        attach_screenshot(page, "My apps после добавления")
