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
@allure.title("Добавление приложения из результатов поиска и проверка, что оно появилось в My apps")
def test_add_app_happy_path(page: Page) -> None:
    """Добавление приложения — единственная точка входа во весь остальной
    функционал (reviews, ASO, keywords недоступны без привязанного
    приложения), поэтому регрессия здесь блокирует продукт целиком для
    нового пользователя.
    """
    with allure.step("Открыть My apps и подготовить аккаунт (удалить Claude / освободить слот)"):
        # Переход на воркспейс сразу редиректит на список приложений
        # (?appType=apps...), отдельный клик по "My apps" не нужен.
        page.goto(f"{BASE_URL}/apps/{WORKSPACE}")
        prepare_account_for_add(page)
        attach_screenshot(page, "My apps перед добавлением")

    with allure.step(f"Найти '{APP_NAME}' в результатах App Store (страна {COUNTRY})"):
        # + Add app -> страница /app/add. open_app_store_result сам
        # заполняет форму, дожидается реальной загрузки карточки (не
        # skeleton-заглушки) и возвращает её — поэтому скриншот ниже
        # снимается уже с прогруженными результатами.
        header_add_app_button(page).click()
        result_card = open_app_store_result(page)
        attach_screenshot(page, "Результаты поиска — карточка найдена")

    with allure.step(f"Добавить '{APP_NAME}' и дождаться подтверждения 'App added!'"):
        result_card.get_by_role("button", name="Add app").click()
        expect(
            page.get_by_text("App added!"),
            "После клика 'Add app' не появилось подтверждение 'App added!'",
        ).to_be_visible()
        attach_screenshot(page, "Подтверждение 'App added!'")

    with allure.step("Проверить, что приложение появилось в списке My apps"):
        page.get_by_role("link", name="My apps & competitors").click()
        expect(
            my_apps_card(page),
            f"Приложение '{APP_NAME}' не найдено в списке My apps после добавления",
        ).to_be_visible()
        attach_screenshot(page, "My apps после добавления")
