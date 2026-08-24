import pytest

from tablet_ai.apps.dispatch import (
    CapabilityError,
    build_navigate_action,
    build_open_action,
    build_open_url_action,
    build_search_action,
    build_search_location_action,
)


def test_build_open_action_brave():
    action = build_open_action("brave")
    assert action.method == "open_app"
    assert action.package == "com.brave.browser"


def test_build_search_action_brave_encodes_query():
    action = build_search_action("brave", "harga batubara hari ini")
    assert action.method == "send_intent"
    assert "search.brave.com" in action.uri
    assert "harga%20batubara" in action.uri


def test_search_on_app_without_capability_raises():
    with pytest.raises(CapabilityError):
        build_search_action("youtube", "anything")


def test_open_on_unknown_app_raises():
    with pytest.raises(CapabilityError):
        build_open_action("not_a_real_app")


def test_build_open_url_action_youtube():
    action = build_open_url_action("youtube", "https://youtube.com/watch?v=123")
    assert action.method == "send_intent"
    assert action.uri == "https://youtube.com/watch?v=123"


def test_build_search_location_action_maps():
    action = build_search_location_action("maps", "Jakarta")
    assert action.method == "send_intent"
    assert action.uri.startswith("geo:")


def test_build_navigate_action_maps():
    action = build_navigate_action("maps", "Bandung")
    assert action.uri.startswith("google.navigation:")


def test_navigate_on_unsupported_app_raises():
    with pytest.raises(CapabilityError):
        build_navigate_action("brave", "Jakarta")
