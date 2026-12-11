"""Download KPX EPSIS's two generator lists, the public plant roster.

Reads: EPSIS 발전기 세부내역 (selectEkfaFclDtlGrid.do, one request per year) and EPSIS
  발전기별 발전설비 (selectEkpoBcr.ajax, one request per energy source).
Writes: data/raw/kepco/epsis_roster/epsis_generator_details_<year>.js and
  data/raw/kepco/epsis_roster/epsis_generators_<date>/epsis_generators_<code>.js, for
  clean/plant_roster.py.
Decisions: none.

EPSIS (epsis.kpx.or.kr, Korea Power Exchange) publishes two generator lists. The yearly one,
발전기 세부내역 (menu 020600), lists every generating unit of the members as it stood at the
end of each year from 2012, with type, name, unit capacity (kW), count, commissioning (준공,
"YYYY.M"), fuel, makers, company, use and location. A year once published is served again
byte for byte (every year from 2012 to 2025 fetched twice on 2026-12-03 was identical), so
those files are recorded by URL and SHA-256 only. The current one, 발전기별 발전설비 (menu
020901), lists every generator registered today, with company, capacity (MW), energy source,
type, region and district, but no dates. It serves today only (its date parameter is
ignored), so each fetch is a dated snapshot to mirror. Neither needs a key or a session. Both
answer a plain form POST with JavaScript that pushes one object per row into ``gridData``.
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
import re

import pandas as pd
import requests

from nzk_emissions_kepco import KEPCO_RAW_DIR

DETAILS_URL = "https://epsis.kpx.or.kr/epsisnew/selectEkfaFclDtlGrid.do"
DETAILS_PAGE = "https://epsis.kpx.or.kr/epsisnew/selectEkfaFclDtlChart.do?menuId=020600"
GENERATORS_URL = "https://epsis.kpx.or.kr/epsisnew/selectEkpoBcr.ajax"
GENERATORS_PAGE = "https://epsis.kpx.or.kr/epsisnew/selectEkpoBcrGrid.do?menuId=020901"
FIRST_YEAR = 2012
DEFAULT_RAW_DIR = KEPCO_RAW_DIR / "epsis_roster"
# The energy-source codes of 발전기별 발전설비 (its 발전원 filter). Each gets one request, so that
# solar (about 190,000 rows, 150 MB) sits in a file of its own.
ENERGY_SOURCES = {
    "01": "가스",
    "02": "바이오에너지",
    "03": "석유",
    "04": "석탄",
    "05": "석탄가스화에너지",
    "06": "수력에너지",
    "07": "양수",
    "08": "연료전지",
    "09": "원자력",
    "10": "태양에너지",
    "11": "폐기물에너지",
    "13": "풍력에너지",
    "14": "해양에너지",
}
# The grids' column headers, by field.
DETAILS_FIELDS = {
    "year": "year",
    "c1": "generation_type",  # 발전원: 기력, 복합화력, 집단에너지, 내연력, 수력, 원자력
    "c2": "unit_name",  # 발전소명
    "c3": "unit_capacity_kw",  # 단위용량
    "c4": "unit_count",  # 대수
    "c5": "capacity_kw",  # 용량
    "c6": "commissioned",  # 준공, "YYYY.M" as served
    "c7": "unit_type",  # 형식: 기력, 복합, 열병합, 내연, PWR, PHWR, 수력, 소수력, 양수, 신재생
    "c8": "fuel",  # 연료
    "c9": "boiler_maker",  # 보일러(NSSS) 제작사
    "c10": "turbine_maker",  # 터빈(수차) 제작사
    "c11": "generator_maker",  # 발전기 제작사
    "c12": "company",  # 발전회사
    "c13": "rated_voltage",  # 정격전압
    "c14": "use",  # 용도별: 사업용, 집단, 신재생
    "c15": "membership",  # 회원
    "c16": "market",  # 시장
    "c17": "dispatch",  # 급전
    "c18": "location",  # 소재지 및 주요생산품목(상용자가)
}
GENERATORS_FIELDS = {
    "c1": "company",  # 회사명
    "c2": "generator_name",  # 발전기명
    "c3": "generator_count",  # 호기
    "c4": "capacity_mw",  # 설비용량
    "c5": "membership",  # 회원구분
    "c6": "dispatch",  # 급전방식
    "c7": "energy_source",  # 발전원
    "c8": "generation_type",  # 발전종류
    "c9": "business",  # 사업구분
    "c10": "region",  # 광역지역
    "c11": "district",  # 세부지역
}
# One statement of the served JavaScript: a variable set to a string, or a pushed row.
_STATEMENT = re.compile(r'\b(c\d+)\s*=\s*"([^"]*)"\s*;|gridData\.push\(\{(.*?)\}\);', re.S)
_PAIR = re.compile(r'"(\w+)"\s*:\s*(?:"([^"]*)"|(c\d+)\b)')


def parse_grid(text: str) -> list[dict[str, str]]:
    """The rows an EPSIS grid response pushes, each field a string as served.

    A field is either a literal or one of the variables ``c1``, ``c2``, ... set just before
    the push, which keep their value until set again (as in the browser).
    """
    variables: dict[str, str] = {}
    rows = []
    for match in _STATEMENT.finditer(text):
        name, value, body = match.groups()
        if body is None:
            variables[name] = value
            continue
        row = {}
        for key, literal, variable in _PAIR.findall(body):
            row[key] = literal if not variable else variables.get(variable, "")
        rows.append(row)
    return rows


def details_path(year: int, raw_dir: Path = DEFAULT_RAW_DIR) -> Path:
    return raw_dir / f"epsis_generator_details_{year}.js"


def generators_path(snapshot: dt.date, code: str, raw_dir: Path = DEFAULT_RAW_DIR) -> Path:
    return raw_dir / f"epsis_generators_{snapshot:%Y-%m-%d}" / f"epsis_generators_{code}.js"


def read_details(path: Path) -> pd.DataFrame:
    """One year of 발전기 세부내역: one row per unit (or group of identical units)."""
    rows = parse_grid(path.read_text(encoding="utf-8"))
    frame = pd.DataFrame(rows).reindex(columns=list(DETAILS_FIELDS)).rename(columns=DETAILS_FIELDS)
    frame = frame.fillna("")
    for column in ("unit_capacity_kw", "unit_count", "capacity_kw"):
        frame[column] = pd.to_numeric(frame[column].str.replace(",", ""), errors="coerce")
    frame["year"] = pd.to_numeric(frame["year"], errors="raise").astype("int64")
    return frame


def read_generators(path: Path) -> pd.DataFrame:
    """One energy source of 발전기별 발전설비: one row per registered generator."""
    rows = parse_grid(path.read_text(encoding="utf-8"))
    columns = list(GENERATORS_FIELDS)
    frame = pd.DataFrame(rows, columns=columns).rename(columns=GENERATORS_FIELDS).fillna("")
    frame["generator_count"] = pd.to_numeric(frame["generator_count"], errors="coerce")
    frame["capacity_mw"] = pd.to_numeric(frame["capacity_mw"].str.replace(",", ""))
    frame.insert(0, "snapshot_date", path.parent.name.removeprefix("epsis_generators_"))
    return frame


def details_form(year: int) -> dict[str, str]:
    """The form the 발전기 세부내역 page posts for one year, every type."""
    return {"srchDate": str(year), "selGenGubun": "", "srchNm": "", "srchYn": "Y"}


def generators_form(code: str) -> dict[str, str]:
    """The form the 발전기별 발전설비 page posts for one energy source, everything else open."""
    return {
        "srchDate": "",
        "selMemgubun": "",
        "selTelgramform": "",
        "selGensource": code,
        "selGentype": "",
        "selRegion": "",
        "selBusiType": "",
        "menuId": "020400",
    }


def _post(url: str, form: dict[str, str]) -> bytes:
    reply = requests.post(url, data=form, headers={"User-Agent": "Mozilla/5.0"}, timeout=600)
    reply.raise_for_status()
    if b"gridData" not in reply.content:
        raise ValueError(f"EPSIS did not answer {url} with {form} (got {reply.content[:80]!r})")
    return reply.content


def _save(path: Path, content: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    status = "new"
    if path.exists():
        status = "unchanged" if path.read_bytes() == content else "replaced"
    path.write_bytes(content)
    return status


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--start", type=int, default=FIRST_YEAR)
    parser.add_argument(
        "--end", type=int, default=dt.date.today().year - 1, help="last year of the details"
    )
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument(
        "--no-snapshot", action="store_true", help="skip today's 발전기별 발전설비 snapshot"
    )
    args = parser.parse_args(argv)
    for year in range(args.start, args.end + 1):
        content = _post(DETAILS_URL, details_form(year))
        path = details_path(year, args.raw_dir)
        if not parse_grid(content.decode("utf-8")):
            raise SystemExit(f"EPSIS lists no generators for {year}; is the year published?")
        print(f"{_save(path, content)}: {path.name}")
    if not args.no_snapshot:
        today = dt.date.today()
        for code in ENERGY_SOURCES:
            path = generators_path(today, code, args.raw_dir)
            print(f"{_save(path, _post(GENERATORS_URL, generators_form(code)))}: {path.name}")


if __name__ == "__main__":
    main()
