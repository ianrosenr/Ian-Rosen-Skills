"""The question cards of the architecture page template, in Chrome, from disk and with JavaScript off."""
import pytest

from home_world import ROOT
from test_layout import chrome  # noqa: F401 (fixture)

TEMPLATE = ROOT / "skills" / "architecture" / "page" / "templates" / "index.html"


@pytest.fixture
def page(chrome):  # noqa: F811
    context = chrome.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(TEMPLATE.as_uri())
    yield page
    context.close()


def shown(card):
    return card.locator(".q").is_visible(), card.locator(".a").is_visible()


def outline(card):
    return card.evaluate("card => getComputedStyle(card).outlineStyle")


def test_the_navigation_link_goes_to_the_cards(page):
    page.click('nav a[href="#cards"]')
    assert page.url.endswith("#cards") and page.locator("#cards").is_visible()


def test_a_click_flips_a_card_and_the_next_click_flips_it_back(page):
    cards = page.locator("label.flip")
    assert [shown(card) for card in cards.all()] == [(True, False)] * 3
    cards.first.click()
    assert [shown(card) for card in cards.all()] == [(False, True), (True, False), (True, False)]
    cards.first.click()
    assert shown(cards.first) == (True, False)


def test_the_keyboard_flips_a_card_that_shows_the_focus(page):
    card = page.locator("label.flip").first
    assert outline(card) == "none"
    page.locator("#decisions + ul a").last.focus()  # the last link before the cards
    page.keyboard.press("Tab")
    assert outline(card) == "solid"
    page.keyboard.press("Space")
    assert shown(card) == (False, True)
    page.keyboard.press("Space")
    assert shown(card) == (True, False)
