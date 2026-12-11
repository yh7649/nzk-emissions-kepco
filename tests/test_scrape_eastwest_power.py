from nzk_emissions_kepco.scrape.eastwest_power import scraper


def test_enrichment_sources_are_logged() -> None:
    assert (
        scraper.FUEL_MAPPING_REFERENCE
        == "src/nzk_emissions_kepco/reference/kepco_eastwest_power_fuel_type_mapping.csv"
    )
    assert {source["url"] for source in scraper.ENRICHMENT_SOURCES} == {
        "https://www.ewp.co.kr/kor/download/ewp_open/environ_2011.pdf",
        "https://www.ewp.co.kr/kor/download/ewp_open/environ_2016.pdf",
    }
