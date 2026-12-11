"""Download CleanSYS's annual stack emissions for the plants of the five generation companies.

Reads: CleanSYS's annual emissions query (statAnnual.do, then selectAnnualResult.do), one
  request per company, and CLEANSYS_CA_BUNDLE from .env (optional).
Writes: data/raw/kepco/cleansys/cleansys_annual_<company>_<start>_<end>.json, each response
  as served, for plausibility/cleansys.py.
Decisions: none.

CleanSYS (cleansys.or.kr, Korea Environment Corporation) publishes each facility's annual
emissions measured by its stack monitoring (TMS), in kg per year, for TSP, SOx, NOx, HCl,
HF, NH3 and CO from 2015. The page offers a year once it is complete, so last year from June
and the year before that until then (``latest_year``).

The query is a form POST that answers only inside a browser session. Load the page first
for the session cookie, then post with the header ``X-Requested-With: XMLHttpRequest``.
Without either the server answers ``{}``. The parameters are ``s_year``, ``e_year``,
``selectComp`` (the company's short name, such as 중부발전, matched against facility
names), and ``selectArea``, ``selectCompDrop`` and ``selectOrder``, left empty. The
response echoes its parameters, and the file name records the company and years, so a
file can be fetched again and checked against its SHA-256 in kepco_raw_files.csv
(availability ``source``).

The site has served its certificate without the intermediate (GoGetSSL RSA DV CA, from
http://crt.usertrust.com/GoGetSSLRSADVCA.crt). If the check fails, pass --ca-bundle, or
set CLEANSYS_CA_BUNDLE, to a PEM file holding the system bundle plus that intermediate.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re

from dotenv import load_dotenv
import pandas as pd
import requests

from nzk_emissions_kepco import KEPCO_RAW_DIR

PAGE_URL = "https://cleansys.or.kr/statAnnual.do"
QUERY_URL = "https://cleansys.or.kr/selectAnnualResult.do"
FIRST_YEAR = 2015
CA_BUNDLE_ENV = "CLEANSYS_CA_BUNDLE"
DEFAULT_RAW_DIR = KEPCO_RAW_DIR / "cleansys"
# Folder name in data/raw/kepco/: (the query's company name, the panel's company name).
COMPANIES = {
    "eastwest_power": ("동서발전", "Korea East-West Power"),
    "midland_power": ("중부발전", "Korea Midland Power"),
    "southeast_power": ("남동발전", "Korea South-East Power"),
    "southern_power": ("남부발전", "Korea Southern Power"),
    "western_power": ("서부발전", "Korea Western Power"),
}
POLLUTANT_FIELDS = {
    "tsp_kg": "tsp_dscamt",
    "sox_kg": "sox_dscamt",
    "nox_kg": "nox_dscamt",
    "hcl_kg": "hcl_dscamt",
    "hf_kg": "hf_dscamt",
    "nh3_kg": "nh3_dscamt",
    "co_kg": "co_dscamt",
}
FILE_PATTERN = re.compile(r"cleansys_annual_(?P<company>[a-z_]+)_(?P<start>\d{4})_(?P<end>\d{4})")
TLS_HELP = (
    "the certificate check for cleansys.or.kr failed (the site has served an incomplete "
    f"chain): pass --ca-bundle, or set {CA_BUNDLE_ENV}, to a PEM file holding the system "
    "bundle plus GoGetSSL RSA DV CA; --no-verify-tls is a last resort"
)


def latest_year(today: dt.date) -> int:
    """The latest year the page offers: last year from June, the year before until then."""
    return today.year - 1 if today.month >= 6 else today.year - 2


def query_parameters(company: str, start: int, end: int) -> dict[str, str]:
    """The form the page posts for one company's annual emissions."""
    return {
        "s_year": str(start),
        "e_year": str(end),
        "selectArea": "",
        "selectComp": COMPANIES[company][0],
        "selectCompDrop": "",
        "selectOrder": "",
    }


def raw_path(company: str, start: int, end: int, raw_dir: Path = DEFAULT_RAW_DIR) -> Path:
    return raw_dir / f"cleansys_annual_{company}_{start}_{end}.json"


def open_session(verify: bool | str) -> requests.Session:
    """A session holding the cookie the query needs."""
    session = requests.Session()
    session.verify = verify
    session.get(PAGE_URL, timeout=60).raise_for_status()
    return session


def fetch(session: requests.Session, company: str, start: int, end: int) -> bytes:
    """One company's annual emissions, as served. Raises unless the server answered the query."""
    parameters = query_parameters(company, start, end)
    reply = session.post(
        QUERY_URL,
        data=parameters,
        headers={"X-Requested-With": "XMLHttpRequest", "Referer": PAGE_URL},
        timeout=120,
    )
    reply.raise_for_status()
    body = json.loads(reply.content)
    if body.get("result") != "S" or body.get("selectComp") != parameters["selectComp"]:
        raise ValueError(
            f"CleanSYS did not answer the query for {company} (got {reply.content[:80]!r}); "
            "it answers only after the page has set the session cookie"
        )
    return reply.content


def read_annual(path: Path) -> pd.DataFrame:
    """One saved response as a table: one row per facility and year, kg per year."""
    match = FILE_PATTERN.fullmatch(path.stem)
    if match is None or match["company"] not in COMPANIES:
        raise ValueError(f"{path.name} is not named like a CleanSYS annual response")
    company = match["company"]
    body = json.loads(path.read_bytes())
    if body.get("result") != "S" or body.get("selectComp") != COMPANIES[company][0]:
        raise ValueError(f"{path.name} is not an answered query for {COMPANIES[company][0]}")
    rows = [
        {
            "company": company,
            "subsidiary_company": COMPANIES[company][1],
            "fact_code": str(row["fact_code"]),
            "facility_name": row["fact_manage_nm"],
            "year": int(row["examin_year"]),
            **{column: row[field] for column, field in POLLUTANT_FIELDS.items()},
        }
        for row in body["annualResultList"]
    ]
    columns = ["company", "subsidiary_company", "fact_code", "facility_name", "year"]
    frame = pd.DataFrame(rows, columns=[*columns, *POLLUTANT_FIELDS])
    frame[list(POLLUTANT_FIELDS)] = frame[list(POLLUTANT_FIELDS)].astype("float64")
    return frame


def facility_list(annual: pd.DataFrame) -> pd.DataFrame:
    """Each facility code with its name (the latest one) and the years it reports."""
    latest = annual.sort_values("year").groupby("fact_code").tail(1).set_index("fact_code")
    years = annual.groupby("fact_code")["year"].agg(first_year="min", last_year="max")
    return (
        years.join(latest[["company", "facility_name"]])
        .reset_index()
        .sort_values(["company", "fact_code"])[
            ["company", "fact_code", "facility_name", "first_year", "last_year"]
        ]
        .reset_index(drop=True)
    )


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--start", type=int, default=FIRST_YEAR)
    parser.add_argument("--end", type=int, default=latest_year(dt.date.today()))
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument(
        "--ca-bundle",
        type=Path,
        default=os.getenv(CA_BUNDLE_ENV) or None,
        help=f"PEM file to verify cleansys.or.kr against (default: ${CA_BUNDLE_ENV})",
    )
    parser.add_argument(
        "--verify-tls",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="verify the site's certificate (default); the SHA-256 record still checks files",
    )
    args = parser.parse_args(argv)
    verify: bool | str = str(args.ca_bundle) if args.ca_bundle else True
    if not args.verify_tls:
        verify = False
    try:
        session = open_session(verify)
    except requests.exceptions.SSLError as error:
        raise SystemExit(f"{TLS_HELP} ({error})") from error
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for company in COMPANIES:
        content = fetch(session, company, args.start, args.end)
        path = raw_path(company, args.start, args.end, args.raw_dir)
        status = "new"
        if path.exists():
            status = "unchanged" if path.read_bytes() == content else "replaced"
        path.write_bytes(content)
        saved.append(path)
        print(f"{status}: {path.name}")
    facilities = facility_list(pd.concat(read_annual(path) for path in saved))
    print(facilities.to_string(index=False))


if __name__ == "__main__":
    main()
