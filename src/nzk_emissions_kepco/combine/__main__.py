"""Run the combiner: ``python -m nzk_emissions_kepco.combine``.

Reads: what ``combiner.main`` reads (combiner.py).
Writes: what ``combiner.main`` writes (combiner.py).
Decisions: none.
"""

from nzk_emissions_kepco.combine.combiner import main

if __name__ == "__main__":
    main()
