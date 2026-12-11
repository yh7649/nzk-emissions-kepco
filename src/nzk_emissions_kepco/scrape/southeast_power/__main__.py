"""Run the South-East Power emissions scraper.

Reads: what ``scraper.main`` reads (scraper.py).
Writes: what ``scraper.main`` writes (scraper.py).
Decisions: none.
"""

from nzk_emissions_kepco.scrape.southeast_power.scraper import main

if __name__ == "__main__":
    main()
