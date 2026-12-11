"""The R rules that pick and weight KEPCO's plant months pass their own tests (make test-r)."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAKEFILE = (ROOT / "Makefile").read_text(encoding="utf-8")
R_TESTS = sorted((ROOT / "r").glob("test_*.R"))


def test_make_test_r_runs_every_r_test() -> None:
    recipe = re.search(r"^test-r:.*\n((?:\t.*\n)+)", MAKEFILE, re.M)
    assert recipe, "the Makefile has no test-r target"
    assert R_TESTS
    for script in R_TESTS:
        assert f"r/{script.name}" in recipe.group(1), script.name


def test_every_make_target_is_phony() -> None:
    text = MAKEFILE.replace("\\\n", " ")
    targets = set(re.findall(r"^([a-z][a-z0-9-]*):", text, re.M))
    phony = {
        name
        for line in text.splitlines()
        if line.startswith(".PHONY:")
        for name in line.split(":", 1)[1].split()
    }
    assert targets <= phony, sorted(targets - phony)


@pytest.mark.parametrize("script", R_TESTS, ids=lambda path: path.name)
def test_the_factor_rules_pass_their_r_tests(script: Path) -> None:
    rscript = shutil.which("Rscript")
    if rscript is None:
        pytest.skip(
            "Rscript is not installed, so the R factor rules (make test-r) were not tested"
        )
    result = subprocess.run(
        [rscript, str(script.relative_to(ROOT))],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
