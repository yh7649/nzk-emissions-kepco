"""Run the QC checks: ``python -m nzk_emissions_kepco.qc``.

Reads: what ``qc_checks.main`` reads (qc_checks.py).
Writes: what ``qc_checks.main`` writes (qc_checks.py).
Decisions: none.
"""

from nzk_emissions_kepco.qc.qc_checks import main

if __name__ == "__main__":
    main()
