from tablet_ai.apps.registry import registry


def test_registry_loads_expected_apps():
    keys = {app.key for app in registry.list()}
    assert {"brave", "youtube", "maps", "file_manager"}.issubset(keys)


def test_brave_has_search_capability():
    assert registry.has_capability("brave", "search")


def test_youtube_lacks_search_capability():
    assert not registry.has_capability("youtube", "search")


def test_unknown_app_has_no_capabilities():
    assert not registry.has_capability("not_a_real_app", "open")


def test_as_dict_shape():
    d = registry.as_dict()
    assert "brave" in d
    assert d["brave"]["package"] == "com.brave.browser"
    assert "search" in d["brave"]["capabilities"]
