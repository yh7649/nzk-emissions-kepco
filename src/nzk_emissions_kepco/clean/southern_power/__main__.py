"""Run the Southern Power cleaner.

Reads: what ``cleaner.main`` reads (cleaner.py).
Writes: what ``cleaner.main`` writes (cleaner.py).
Decisions: none.
"""

from nzk_emissions_kepco.clean.southern_power.cleaner import main

if __name__ == "__main__":
    main()
