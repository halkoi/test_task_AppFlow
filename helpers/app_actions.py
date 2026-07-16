"""Вспомогательные функции для сценария добавления приложения на странице
"My apps & competitors" (не относятся к самому телу теста)."""

import time

from playwright.sync_api import Page, expect

from config.settings import APP_NAME, COUNTRY, SEARCH_TERM


def my_apps_card(page: Page):
    """Карточка конкретного уже добавленного приложения в списке "My apps"."""
    return page.locator("section").filter(has_text=f"App Store{APP_NAME}")


def search_app(page: Page) -> None:
    """Заполняет форму поиска на странице "Add new" и запускает поиск.
    Предполагается, что мы уже находимся на странице /app/add."""
    page.get_by_role("textbox", name="Enter app name, developer, or").fill(SEARCH_TERM)
    page.get_by_role("button", name="Country").click()
    # Плейсхолдер "Search" совпадает и с полем поиска в дропдауне страны,
    # и с поиском в левом сайдбаре — скоупим на диалог, чтобы не поймать
    # strict mode violation.
    page.get_by_role("dialog").get_by_placeholder("Search").fill(COUNTRY)
    page.get_by_text(COUNTRY, exact=True).click()
    page.get_by_role("button", name="Search").click()


def find_app_store_card(page: Page, timeout_ms: int = 4000):
    """Одна попытка найти именно ту, полностью отрендеренную карточку
    приложения в App Store среди результатов поиска. Никогда не бросает
    исключение — возвращает None, если карточка не появилась за timeout_ms,
    решение о повторной попытке остаётся за вызывающим кодом.

    Список результатов виртуализирован (virtuoso), поэтому порядок элементов
    в DOM не всегда совпадает с визуальным порядком — `.first`/`.nth()` по
    нескоупленной кнопке "Add app" непредсказуем и может добавить не то
    приложение. Та же цепочка фильтров по тексту/кнопке дополнительно
    матчится на внешнюю обёртку всего блока "Results for App Store" (она тоже
    "содержит" этот текст и подходящую кнопку — просто вместе со всеми
    остальными карточками), а какая из них окажется первой/последней в
    порядке DOM — нестабильно, поэтому `.first`/`.last` тут тоже флакуют.
    Вместо угадывания порядка карточка выбирается по структурному факту,
    которому соответствует только настоящая карточка: ровно одна кнопка
    "Add app" (у обёртки их 50+).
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


def open_app_store_result(page: Page):
    """Заполняет форму поиска, дожидается появления карточки нужного
    приложения в результатах App Store и возвращает её.

    Устойчива к тому, что блок App Store иногда зависает на skeleton-
    заглушках, пока остальные источники уже отрендерились (реальная
    особенность бэкенда/рендеринга продукта, а не проблема локатора).
    Повторный клик по "Search" с теми же параметрами не форсирует новый
    запрос, поэтому восстановление — полный reload + заново пройти форму.

    Бросает AssertionError с понятным сообщением, если карточка так и не
    появилась после всех попыток."""
    search_app(page)
    card = find_app_store_card(page)
    for _ in range(2):
        if card is not None:
            return card
        page.reload()
        search_app(page)
        card = find_app_store_card(page, timeout_ms=8000)
    raise AssertionError(
        f"Карточка '{APP_NAME}' не появилась в результатах App Store "
        f"после поиска '{SEARCH_TERM}' (страна {COUNTRY}) и повторных попыток с reload. "
        f"Текущий URL: {page.url}"
    )


def delete_card(card) -> None:
    page = card.page
    # У иконок карточки (звезда / копировать / удалить) нет aria-label,
    # title или data-testid (проверено вживую через devtools) — семантического
    # якоря в разметке просто не существует, позиционный индекс здесь
    # осознанный выбор, а не недосмотр.
    card.get_by_role("button").nth(2).click()
    page.get_by_role("button", name="Yes").click()
    expect(page.get_by_text("App removed!")).to_be_visible()


def free_up_app_slot(page: Page) -> None:
    """На Free-плане лимит — 2 приложения суммарно по всем платформам
    (из тултипа лимита самого AppFollow: "1 application on both App Store and
    Google Play... counts as 2 apps"), поэтому очистка должна считать любые
    карточки, а не только App Store. Ссылки "Keywords"/"Integrations" есть у
    любой добавленной карточки независимо от стора.

    Список отсортирован "Added first" -> карточка с индексом 0 — это
    изначальное базовое приложение; удаляем всё, что сверх него, чтобы
    всегда был свободный слот для добавления.
    """
    cards = page.locator("section").filter(has_text="Keywords").filter(has_text="Integrations")
    cards.first.wait_for(state="visible")
    while cards.count() >= 2:
        delete_card(cards.nth(cards.count() - 1))
