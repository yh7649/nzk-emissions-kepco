"""No scraper error, printout or metadata path can carry the data.go.kr key or a home path."""

from __future__ import annotations

from collections.abc import Callable
import traceback
from urllib.parse import quote, quote_plus

import pytest
import requests

import nzk_emissions_kepco as paths
from nzk_emissions_kepco.scrape import period_snapshot
from nzk_emissions_kepco.scrape.eastwest_power import scraper as eastwest
from nzk_emissions_kepco.scrape.khnp import generation_scraper as khnp
from nzk_emissions_kepco.scrape.midland_power import generation_scraper as midland
from nzk_emissions_kepco.scrape.southern_power import emissions_scraper as southern_emissions
from nzk_emissions_kepco.scrape.southern_power import generation_scraper as southern_generation
from nzk_emissions_kepco.scrape.southern_power import hourly_generation_scraper as southern_hourly
from nzk_emissions_kepco.scrape.western_power import scraper as western

KEY = "Secret+Key/With=Padding=="
API_URL = "https://apis.data.go.kr/test/endpoint"
KEY_FORMS = {KEY, quote(KEY, safe=""), quote_plus(KEY)}


class EchoingErrorResponse:
    """A provider reply that fails and echoes the request back, key and all."""

    status_code = 403
    url = f"{API_URL}?serviceKey={quote(KEY, safe='')}"
    text = f"<error>SERVICE KEY {KEY} at {url}</error>"
    content = text.encode()
    headers: dict[str, str] = {}

    def raise_for_status(self) -> None:
        raise requests.HTTPError(f"403 Client Error: Forbidden for url: {self.url}")

    def json(self) -> object:
        raise ValueError("not JSON")


def connection_error(*args: object, **kwargs: object) -> object:
    raise requests.ConnectionError(
        f"HTTPSConnectionPool(host='apis.data.go.kr', port=443): Max retries exceeded "
        f"with url: /test/endpoint?serviceKey={quote(KEY, safe='')}"
    )


REQUESTS: dict[str, Callable[[], object]] = {
    "eastwest": lambda: eastwest.request_page(API_URL, KEY, 1, 10, 5, retries=1),
    "western": lambda: western.request_page(API_URL, KEY, 1, 10, 5, retries=1),
    "southern emissions": lambda: southern_emissions.request_page(
        API_URL, KEY, 1, 10, 5, retries=1
    ),
    "southern generation": lambda: southern_generation.request_page(
        API_URL, KEY, 1, 10, "20210101", "20210131", 5, retries=1
    ),
    "southern hourly": lambda: southern_hourly.request_page(
        api_url=API_URL,
        service_key=KEY,
        page=1,
        per_page=10,
        start_date="20210101",
        end_date="20210131",
        timeout=5,
        retries=1,
        plant_code="A",
    ),
    "midland": lambda: midland.request_page(API_URL, KEY, 1, 10, "202101", "202112", 5),
    "khnp": lambda: khnp.request_generation(API_URL, KEY, 5),
}


def assert_no_key(text: str) -> None:
    for form in KEY_FORMS:
        assert form not in text


@pytest.mark.parametrize("name", sorted(REQUESTS))
@pytest.mark.parametrize("failure", ["http_error", "connection_error"])
def test_a_failed_request_never_shows_the_key(
    name: str, failure: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    fake_get = connection_error if failure == "connection_error" else EchoingErrorResponse
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: fake_get())
    monkeypatch.setattr("time.sleep", lambda seconds: None)

    with pytest.raises(RuntimeError) as raised:
        REQUESTS[name]()

    # The whole traceback a user would see, chained exceptions included.
    assert_no_key("".join(traceback.format_exception(raised.value)))
    captured = capsys.readouterr()
    assert_no_key(captured.out + captured.err)


def test_redact_secret_removes_every_form_of_the_key() -> None:
    text = f"a {KEY} b {quote(KEY, safe='')} c {quote_plus(KEY)}"
    redacted = period_snapshot.redact_secret(text, KEY)
    assert_no_key(redacted)
    assert redacted.count("REDACTED") == 3
    assert period_snapshot.redact_secret("unchanged", None) == "unchanged"


def test_metadata_paths_are_relative_to_the_workspace(
    tmp_path: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paths, "WORKSPACE_ROOT", tmp_path)
    inside = tmp_path / "data" / "raw" / "kepco" / "khnp" / "khnp_daily_generation.csv"

    assert period_snapshot.workspace_relative(inside) == (
        "data/raw/kepco/khnp/khnp_daily_generation.csv"
    )
    assert period_snapshot.workspace_relative("/elsewhere/file.csv") == "file.csv"
