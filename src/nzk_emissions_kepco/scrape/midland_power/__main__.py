"""Run the Midland Power generation scraper.

Reads: what ``generation_scraper.main`` reads (generation_scraper.py).
Writes: what ``generation_scraper.main`` writes (generation_scraper.py).
Decisions: none.
"""

from nzk_emissions_kepco.scrape.midland_power.generation_scraper import main

if __name__ == "__main__":
    main()
