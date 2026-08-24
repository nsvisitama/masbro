from tablet_ai.agent.command_parser import parse


def test_buka_brave():
    result = parse("Buka Brave.")
    assert result is not None
    assert result.action == "apps_open"
    assert result.params["app"] == "brave"


def test_buka_youtube():
    result = parse("Buka YouTube.")
    assert result is not None
    assert result.action == "apps_open"
    assert result.params["app"] == "youtube"


def test_cari_di_brave():
    result = parse("Cari informasi cuaca Jakarta di Brave.")
    assert result is not None
    assert result.action == "browser_search"
    assert result.params["app"] == "brave"
    assert result.params["query"] == "informasi cuaca jakarta"


def test_cari_di_app_without_search_capability_falls_through():
    # youtube has no "search" capability -> should not match browser_search
    result = parse("Cari lagu di YouTube.")
    assert result is None


def test_baterai_berapa():
    result = parse("Baterai berapa?")
    assert result is not None
    assert result.action == "get_device_status"
    assert result.params["metric"] == "battery"


def test_brightness():
    result = parse("Turunkan brightness ke 30 persen.")
    assert result is not None
    assert result.action == "set_brightness"
    assert result.params["level"] == 30


def test_volume():
    result = parse("Atur volume ke 50 persen.")
    assert result is not None
    assert result.action == "set_volume"
    assert result.params["level"] == 50


def test_tampilkan_lima_error_terakhir():
    result = parse("Tampilkan lima error terakhir.")
    assert result is not None
    assert result.action == "query_logs"
    assert result.params == {"level": "error", "limit": 5}


def test_tampilkan_n_error_terakhir_with_digit():
    result = parse("Tampilkan 3 error terakhir.")
    assert result is not None
    assert result.params["limit"] == 3


def test_rata_rata_ram_satu_jam():
    result = parse("Berapa rata-rata penggunaan RAM satu jam terakhir?")
    assert result is not None
    assert result.action == "query_server_metrics"
    assert result.params == {
        "metric": "ram_used_mb",
        "aggregation": "average",
        "range": "1h",
    }


def test_unmatched_command_returns_none():
    assert parse("Tolong nyanyikan lagu ulang tahun.") is None


def test_buka_unknown_app_returns_none():
    assert parse("Buka aplikasi yang tidak ada.") is None
