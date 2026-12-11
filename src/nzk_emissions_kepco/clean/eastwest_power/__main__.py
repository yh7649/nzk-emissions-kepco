"""Run the East-West Power cleaner.

Reads: what ``cleaner.main`` reads (cleaner.py).
Writes: what ``cleaner.main`` writes (cleaner.py).
Decisions: none.
"""

from nzk_emissions_kepco.clean.eastwest_power.cleaner import main

if __name__ == "__main__":
    main()
