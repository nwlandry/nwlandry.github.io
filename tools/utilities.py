import calendar
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

MONTH_TO_NUM = {
    "january": "01",
    "february": "02",
    "march": "03",
    "april": "04",
    "may": "05",
    "june": "06",
    "july": "07",
    "august": "08",
    "september": "09",
    "october": "10",
    "november": "11",
    "december": "12",
}

NUM_TO_MONTH = {v: k.capitalize() for k, v in MONTH_TO_NUM.items()}

LATEX_SPECIAL_CHARS = {
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

LATEX_ESCAPE_RE = re.compile(r"([&%$#_{}~^])")


def escape_latex(text: Any) -> str:
    if text is None:
        return ""
    s = str(text).replace("\\", r"\textbackslash{}")
    return LATEX_ESCAPE_RE.sub(lambda m: LATEX_SPECIAL_CHARS[m.group(1)], s)


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if isinstance(data, dict) else {}


def to_bound(date_str: str, is_end: bool) -> str:
    """Normalize YYYY, YYYY-MM, or YYYY-MM-DD to a comparable YYYY-MM-DD bound."""
    parts = date_str.strip().split("-")
    if len(parts) == 1 and len(parts[0]) == 4:
        return f"{parts[0]}-12-31" if is_end else f"{parts[0]}-01-01"
    if len(parts) == 2 and len(parts[0]) == 4:
        y_int, m_int = int(parts[0]), int(parts[1])
        day = calendar.monthrange(y_int, m_int)[1] if is_end else 1
        return f"{y_int:04d}-{m_int:02d}-{day:02d}"
    return date_str.strip()[:10]


def format_date(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def extract_year(date_str: str) -> str:
    match = re.match(r"^(\d{4})", date_str.strip())
    return match.group(1) if match else date_str


def in_date_range(
    date_str: str, start_date: str | None = None, end_date: str | None = None
) -> bool:
    if not start_date and not end_date:
        return True
    if not date_str:
        return False

    lo = to_bound(start_date, is_end=False) if start_date else "0000-01-01"
    hi = to_bound(end_date, is_end=True) if end_date else "9999-12-31"
    entry_lo = to_bound(date_str, is_end=False)
    entry_hi = to_bound(date_str, is_end=True)
    return entry_hi >= lo and entry_lo <= hi


def human_date(norm_date: str) -> str:
    s = norm_date.strip()
    if not s:
        return ""
    parts = s.split("-")
    if len(parts) == 3:
        y, m, d = parts
        return f"{NUM_TO_MONTH.get(m, m)} {int(d)}, {y}"
    if len(parts) == 2:
        y, m = parts
        return f"{NUM_TO_MONTH.get(m, m)} {y}"
    return s


def normalize_date_str(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (date, datetime)):
        return raw.strftime("%Y-%m-%d")

    s = str(raw).strip()
    if not s:
        return ""

    match = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if match:
        month_num = MONTH_TO_NUM.get(match.group(1).lower())
        if month_num:
            return f"{match.group(2)}-{month_num}"

    return s


def date_bounds(entry: dict[str, Any]) -> tuple[str, str]:
    """Return (earliest_yyyy_mm_dd, latest_yyyy_mm_dd) for filtering and sorting."""
    start_raw = format_date(entry.get("start_date"))
    end_raw = format_date(entry.get("end_date"))

    range_match = re.match(r"^(\d{4})\s*[-–]\s*(\d{4})$", start_raw)
    if range_match:
        start_raw = range_match.group(1)
        if not end_raw:
            end_raw = range_match.group(2)

    lo = to_bound(start_raw, is_end=False) if start_raw else "0000-01-01"
    if end_raw:
        hi = to_bound(end_raw, is_end=True)
    elif start_raw:
        hi = "9999-12-31"
    else:
        hi = "0000-01-01"
    return lo, hi


def overlaps_range(
    entry: dict[str, Any], start_date: str | None = None, end_date: str | None = None
) -> bool:
    if not start_date and not end_date:
        return True
    entry_lo, entry_hi = date_bounds(entry)
    filter_lo = to_bound(start_date, is_end=False) if start_date else "0000-01-01"
    filter_hi = to_bound(end_date, is_end=True) if end_date else "9999-12-31"
    return entry_hi >= filter_lo and entry_lo <= filter_hi


def format_date_span(entry: dict[str, Any]) -> str:
    start_raw = format_date(entry.get("start_date"))
    end_raw = format_date(entry.get("end_date"))

    start_tex = escape_latex(human_date(start_raw)) if start_raw else ""
    if not start_tex:
        return ""

    if re.match(r"^\d{4}\s*[-–]\s*\d{4}$", start_raw):
        return start_tex

    if end_raw:
        end_tex = escape_latex(human_date(end_raw))
        return f"{start_tex}--{end_tex}"
    return f"{start_tex}--"


def format_notes(raw_notes: Any) -> list[str]:
    if not raw_notes:
        return []
    items = raw_notes if isinstance(raw_notes, list) else [raw_notes]
    formatted: list[str] = []
    for note in items:
        if isinstance(note, str):
            formatted.append(escape_latex(note))
        elif isinstance(note, dict):
            for k, v in note.items():
                if v not in (None, ""):
                    label = str(k).replace("_", " ").capitalize()
                    formatted.append(f"{escape_latex(label)}: {escape_latex(v)}")
    return formatted


def parse_token_to_iso(token: str, is_end: bool = False) -> str:
    s = token.strip()
    if not s:
        return ""

    # Season + Year (e.g., "Fall 2026", "Spring 2021", "Summer 2019")
    season_match = re.match(r"^(spring|summer|fall|autumn|winter)\s+(\d{4})$", s, re.IGNORECASE)
    if season_match:
        season = season_match.group(1).lower()
        year = season_match.group(2)
        if season == "spring":
            return f"{year}-05" if is_end else f"{year}-01"
        if season == "summer":
            return f"{year}-08" if is_end else f"{year}-06"
        if season in ("fall", "autumn"):
            return f"{year}-12" if is_end else f"{year}-09"
        if season == "winter":
            return f"{year}-03" if is_end else f"{year}-01"

    # Month Name + Year (e.g., "November 2018")
    month_match = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if month_match:
        m_num = MONTH_TO_NUM.get(month_match.group(1).lower())
        if m_num:
            return f"{month_match.group(2)}-{m_num}"

    return s