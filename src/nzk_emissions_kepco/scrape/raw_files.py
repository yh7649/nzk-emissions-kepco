"""Record every KEPCO raw file: which its source can serve again, and which only we hold.

Reads: data/raw/kepco/ (every file) and reference/kepco_raw_files.csv (with --check or --fetch).
  With --fetch, it also reads the mirror named by --from or KEPCO_RAW_URL, else the public
  kepco-raw-v1 release.
Writes: results/diagnostics/kepco/kepco_raw_files.csv. With --fetch, it also writes the missing
  raw files into data/raw/kepco/.
Decisions: none.

The latest copy of every raw file lives in the workspace (data/raw/kepco/, gitignored), under
the rule in docs/factors.md §3. A file its source can serve again unchanged is recorded by
URL and SHA-256 only (``source``). A file it cannot (rolling API windows, data-portal files
the provider replaces, website exports that no longer reach back, archived web pages) is also
mirrored as an asset of the kepco-raw-v1 GitHub release (``release``). A file only the
project owner holds stays off every release and is recorded by checksum only (``private``).
None is recorded today. The one there was, a teammate-compiled plant roster, was replaced on
2026-12-03 by EPSIS's public generator lists (``epsis_roster/``).

``kepco_raw_files.csv`` is the reviewed record. This module rebuilds the record from the
workspace into results/ for review, and ``--check`` fails if the packaged one differs. Code
never writes the package. ``--fetch`` (``make inputs``) does the reverse. It copies
every missing ``release`` file from the mirror (the public kepco-raw-v1 release, or a URL or
local folder given with ``--from`` or ``KEPCO_RAW_URL``) and checks it against its recorded
SHA-256.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys

import pandas as pd
import requests

from nzk_emissions_kepco import KEPCO_RAW_DIR, RAW_DIR, REFERENCE_DIR, RESULTS_DIAGNOSTICS_DIR

KEPCO_FILES_FILENAME = "kepco_raw_files.csv"
INPUT_FILE_COLUMNS = (
    "file_id",
    "path",
    "sha256",
    "release_asset",
    "required",
    "needed_by",
    "source_url",
    "license",
    "note",
)
AVAILABILITY = {"release", "source", "private"}
MIRROR_ENV = "KEPCO_RAW_URL"
# The public mirror, used when neither --from nor KEPCO_RAW_URL names another.
MIRROR_URL = "https://github.com/yh7649/nzk-emissions-kepco/releases/download/kepco-raw-v1"
DEFAULT_OUTPUT = RESULTS_DIAGNOSTICS_DIR / "kepco" / KEPCO_FILES_FILENAME
DATA_GO_KR_TERMS = "data.go.kr open data; 이용허락범위 제한 없음 on the dataset page (2026-12-03)"


@dataclass(frozen=True)
class Source:
    """How one group of raw files was obtained, and whether its source can serve it again."""

    pattern: str  # regular expression on the path under data/raw/kepco/
    source_url: str
    availability: str  # release, source or private (AVAILABILITY)
    license: str
    note: str
    needed_by: str = "make panel"


SOURCES = (
    Source(
        r"eastwest_power/",
        "https://www.data.go.kr/data/15099768/fileData.do",
        "release",
        DATA_GO_KR_TERMS,
        "Data-portal file dataset; the provider replaces the file on update and the API "
        "serves only the current version.",
    ),
    Source(
        r"western_power/",
        "https://www.data.go.kr/data/15099592/fileData.do",
        "release",
        DATA_GO_KR_TERMS,
        "Data-portal file dataset; the provider replaces the file on update and the API "
        "serves only the current version.",
    ),
    Source(
        r"southern_power/southern_power_air_pollutant_emissions",
        "https://www.data.go.kr/data/15099713/fileData.do",
        "release",
        DATA_GO_KR_TERMS,
        "Data-portal file dataset; the provider replaces the file on update and the API "
        "serves only the current version.",
    ),
    Source(
        r"southern_power/southern_power_annual_generation",
        "https://www.data.go.kr/data/15127550/fileData.do",
        "release",
        DATA_GO_KR_TERMS,
        "Data-portal file download by attachment id; replaced when the provider updates it.",
    ),
    Source(
        r"southern_power/southern_power_daily_generation",
        "https://www.data.go.kr/data/15125305/openapi.do",
        "release",
        DATA_GO_KR_TERMS,
        "Open API queried by date range (1900-01-01 to 2026-06-16). It could serve these "
        "dates again, but revisions at source cannot be ruled out and a fresh response "
        "never matches byte for byte; mirrored to be safe.",
    ),
    Source(
        r"southeast_power/southeast_power_daily_air_pollutant_emissions",
        "https://www.data.go.kr/data/15131510/fileData.do",
        "release",
        "Korea South-East Power website export; 이용허락범위 제한 없음 on the dataset page (2026-12-03)",
        "Website CSV exports, one per year. The provider returned nothing before "
        "2020-07-16 although it advertises 2015 onward, so older periods are not served.",
    ),
    Source(
        r"southeast_power/southeast_power_monthly_generation",
        "https://www.data.go.kr/data/15131512/fileData.do",
        "release",
        "Korea South-East Power website export; 이용허락범위 제한 없음 on the dataset page (2026-12-09)",
        "Website CSV exports of monthly unit generation (koenergy.kr nfdt01), one per year.",
    ),
    Source(
        r"midland_power/generation/",
        "https://www.data.go.kr/data/15084753/openapi.do",
        "release",
        DATA_GO_KR_TERMS,
        "Open API queried by month range (2012-01 to 2026-06). It could serve these months "
        "again, but revisions at source cannot be ruled out and a fresh response never "
        "matches byte for byte; mirrored to be safe.",
        "make generation",
    ),
    Source(
        r"khnp/",
        "https://www.data.go.kr/data/15157705/openapi.do",
        "release",
        DATA_GO_KR_TERMS,
        "Rolling API: it returns the last few days and ignores date parameters.",
        "make generation",
    ),
    Source(
        r"plant_location_dates/",
        "",
        "release",
        "Each archived page's own terms; OpenStreetMap data under ODbL",
        "Snapshot of the official pages behind kepco_plant_location_dates.csv; web pages "
        "change, so the snapshot is the evidence.",
        "evidence for kepco_plant_location_dates.csv",
    ),
    Source(
        r"epsis/",
        "https://epsis.kpx.or.kr/epsisnew/selectEkgeGepGesGrid.do?menuId=060102",
        "release",
        "KPX EPSIS statistics; terms on the EPSIS site",
        "EPSIS annual generation by energy source, as the page stood when fetched; EPSIS "
        "revises past years and the page grows each year.",
        "make epsis (research)",
    ),
    Source(
        r"epsis_roster/epsis_generator_details_",
        "https://epsis.kpx.or.kr/epsisnew/selectEkfaFclDtlChart.do?menuId=020600",
        "source",
        "KPX EPSIS statistics; terms on the EPSIS site",
        "EPSIS 발전기 세부내역, every generating unit at the end of the year in the file name "
        "(make roster-fetch): POST https://epsis.kpx.or.kr/epsisnew/selectEkfaFclDtlGrid.do "
        "with srchDate the year, srchYn Y, selGenGubun and srchNm empty. No key or session. "
        "Every year 2012-2025 fetched twice on 2026-12-03 was identical.",
        "make roster",
    ),
    Source(
        r"epsis_roster/epsis_generators_",
        "https://epsis.kpx.or.kr/epsisnew/selectEkpoBcrGrid.do?menuId=020901",
        "release",
        "KPX EPSIS statistics; terms on the EPSIS site",
        "EPSIS 발전기별 발전설비, every generator registered on the date in the folder name, one "
        "file per energy source code (make roster-fetch): POST "
        "https://epsis.kpx.or.kr/epsisnew/selectEkpoBcr.ajax with selGensource the code and "
        "menuId 020400. It serves today only, so each snapshot is mirrored.",
        "make roster",
    ),
    Source(
        r"cleansys/",
        "https://cleansys.or.kr/statAnnual.do",
        "source",
        "Korea Environment Corporation CleanSYS statistics; terms on the CleanSYS site",
        "Annual TMS emissions by facility (kg/yr), one response per company (make cleansys): "
        "POST https://cleansys.or.kr/selectAnnualResult.do with s_year and e_year from the "
        "file name, selectComp the company's short name (e.g. 중부발전) and selectArea, "
        "selectCompDrop and selectOrder empty. It answers only after statAnnual.do has set "
        "the session cookie and with the header X-Requested-With: XMLHttpRequest. The "
        "response echoes its parameters; fetches on 2026-12-03 hours apart were identical.",
        "make cleansys-check (research)",
    ),
    Source(
        r"crea/",
        "https://energyandcleanair.org/wp/wp-content/uploads/2021/04/"
        "HIA_South-Korea_April-2021.pdf",
        "source",
        "CREA publication; not redistributed here",
        "Published report (appendix 2 gives the coal stack geometry); download it again "
        "from the source URL.",
        "make stacks",
    ),
)


def classify(path: str) -> Source:
    matches = [source for source in SOURCES if re.match(source.pattern, path)]
    if len(matches) != 1:
        raise ValueError(f"{path}: matched {len(matches)} raw-file sources, expected one")
    return matches[0]


def asset_name(path: str) -> str:
    """A flat ASCII release-asset name: GitHub renames assets with other characters."""
    name = path.replace("/", "__")
    if not name.isascii():
        stem, _, suffix = name.rpartition(".")
        ascii_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")
        name = f"{ascii_stem}_{hashlib.sha256(path.encode()).hexdigest()[:8]}.{suffix}"
    return name


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build(raw_dir: Path = KEPCO_RAW_DIR) -> pd.DataFrame:
    rows = []
    for file in sorted(p for p in raw_dir.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        relative = file.relative_to(raw_dir).as_posix()
        source = classify(relative)
        rows.append(
            {
                "file_id": re.sub(r"[^A-Za-z0-9]+", "_", relative).strip("_").lower(),
                "path": f"kepco/{relative}",
                "sha256": sha256(file),
                "release_asset": asset_name(relative) if source.availability == "release" else "",
                "required": "false",
                "needed_by": source.needed_by,
                "source_url": source.source_url,
                "license": source.license,
                "note": source.note,
                "availability": source.availability,
            }
        )
    return pd.DataFrame(rows, columns=[*INPUT_FILE_COLUMNS, "availability"])


def load_record(path: Path = REFERENCE_DIR / KEPCO_FILES_FILENAME) -> pd.DataFrame:
    """The packaged record, checked for the columns and values ``fetch`` relies on."""
    record = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = sorted({*INPUT_FILE_COLUMNS, "availability"} - set(record.columns))
    if missing:
        raise ValueError(f"{path.name} is missing columns {missing}")
    if not record["availability"].isin(AVAILABILITY).all():
        raise ValueError(f"{path.name}: availability must be one of {sorted(AVAILABILITY)}")
    if ((record["availability"] == "release") != (record["release_asset"] != "")).any():
        raise ValueError(f"{path.name}: only a release row names a release asset")
    return record


def _download(location: str, asset: str, partial: Path) -> None:
    if location.startswith(("http://", "https://")):
        with requests.get(f"{location.rstrip('/')}/{asset}", stream=True, timeout=120) as reply:
            reply.raise_for_status()
            with partial.open("wb") as handle:
                for chunk in reply.iter_content(chunk_size=1 << 20):
                    handle.write(chunk)
    else:
        shutil.copyfile(Path(location).expanduser() / asset, partial)


def fetch(record: pd.DataFrame, location: str, raw_dir: Path = RAW_DIR) -> list[str]:
    """Copy every missing mirrored file from ``location`` and check its SHA-256.

    Returns one note per file that was fetched, differs, or has to be had elsewhere. Raises
    if a fetched file does not match its record.
    """
    notes: list[str] = []
    failures: list[str] = []
    for row in record.itertuples(index=False):
        target = raw_dir / row.path
        if target.exists():
            if sha256(target) != row.sha256:
                notes.append(f"{row.path} differs from the recorded copy; delete it to fetch it")
            continue
        if row.availability == "private":
            notes.append(f"{row.path}: private, never mirrored; ask the project owner for a copy")
            continue
        if row.availability == "source":
            notes.append(f"{row.path}: not mirrored; download it from {row.source_url}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        try:
            _download(location, row.release_asset, partial)
        except (requests.RequestException, OSError) as error:
            partial.unlink(missing_ok=True)
            notes.append(f"{row.path}: could not fetch {row.release_asset} ({error})")
            continue
        digest = sha256(partial)
        if digest != row.sha256:
            partial.unlink()
            failures.append(f"{row.path}: fetched file has SHA-256 {digest}, not {row.sha256}")
            continue
        partial.rename(target)
        notes.append(f"fetched {row.path}")
    if failures:
        raise ValueError("\n".join(failures))
    return notes


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--raw-dir", type=Path, default=KEPCO_RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="fail if the package differs")
    parser.add_argument("--fetch", action="store_true", help="fetch the missing mirrored files")
    parser.add_argument(
        "--from",
        dest="location",
        help=f"mirror URL or folder (or {MIRROR_ENV}, else {MIRROR_URL})",
    )
    args = parser.parse_args(argv)
    if args.fetch:
        location = args.location or os.environ.get(MIRROR_ENV) or MIRROR_URL
        try:
            notes = fetch(load_record(), location, args.raw_dir.parent)
        except ValueError as error:
            sys.exit(f"error: {error}")
        print("\n".join(notes) or "every mirrored file is already in place")
        return
    table = build(args.raw_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output, index=False)
    counts = table["availability"].value_counts()
    print(
        f"{len(table)} files: {counts.get('release', 0)} mirrored on the release, "
        f"{counts.get('source', 0)} recorded by URL only, {counts.get('private', 0)} private"
    )
    if args.check:
        packaged = REFERENCE_DIR / KEPCO_FILES_FILENAME
        if args.output.read_bytes() != packaged.read_bytes():
            sys.exit(f"{packaged.name} differs from the workspace's raw files ({args.output})")
        print(f"{packaged.name} matches the workspace")
        return
    print(f"wrote {args.output}; review it and copy it to {REFERENCE_DIR}")


if __name__ == "__main__":
    main()
