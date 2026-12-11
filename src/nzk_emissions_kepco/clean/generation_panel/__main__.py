"""Build the generation-only monthly panel.

Reads: what ``panel.main`` reads (panel.py).
Writes: what ``panel.main`` writes (panel.py).
Decisions: none.
"""

from nzk_emissions_kepco.clean.generation_panel.panel import main

if __name__ == "__main__":
    main()
