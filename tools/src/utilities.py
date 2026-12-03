from __future__ import annotations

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

SEASON_MONTH_BOUNDS = {
    "spring": ("01", "05"),
    "summer": ("06", "08"),
    "fall": ("09", "12"),
    "autumn": ("09", "12"),
    "winter": ("01", "03"),
}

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


def load_yaml(path: Path) -> Any:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def normalize_date(value: Any, is_end: bool = False) -> str:
    """Normalize dates, Month YYYY, or Season YYYY into a YYYY[-MM[-DD]] string."""
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")

    s = str(value).strip()
    if not s or s.lower() == "present":
        return ""

    season_match = re.match(
        r"^(spring|summer|fall|autumn|winter)\s+(\d{4})$", s, re.IGNORECASE
    )
    if season_match:
        start_m, end_m = SEASON_MONTH_BOUNDS[season_match.group(1).lower()]
        month = end_m if is_end else start_m
        return f"{season_match.group(2)}-{month}"

    month_match = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if month_match:
        m_num = MONTH_TO_NUM.get(month_match.group(1).lower())
        if m_num:
            return f"{month_match.group(2)}-{m_num}"

    return s


def to_bound(date_val: Any, is_end: bool) -> str:
    """Convert a date value/string to a comparable YYYY-MM-DD bound."""
    norm = normalize_date(date_val, is_end=is_end)
    if not norm:
        return ""
    parts = norm.split("-")
    if len(parts) == 1 and len(parts[0]) == 4:
        return f"{parts[0]}-12-31" if is_end else f"{parts[0]}-01-01"
    if len(parts) == 2 and len(parts[0]) == 4:
        y_int, m_int = int(parts[0]), int(parts[1])
        day = calendar.monthrange(y_int, m_int)[1] if is_end else 1
        return f"{y_int:04d}-{m_int:02d}-{day:02d}"
    return norm[:10]


def extract_year(date_val: Any) -> str:
    norm = normalize_date(date_val)
    match = re.match(r"^(\d{4})", norm)
    return match.group(1) if match else norm


def format_human_date(date_val: Any) -> str:
    """Format a date value/string for human-readable LaTeX display."""
    raw = (
        ""
        if date_val is None
        else (
            date_val.strftime("%Y-%m-%d")
            if isinstance(date_val, (date, datetime))
            else str(date_val).strip()
        )
    )
    if not raw or raw.lower() == "present":
        return ""

    range_match = re.match(r"^(\d{4})\s*[-–]\s*(\d{4})$", raw)
    if range_match:
        return f"{range_match.group(1)}--{range_match.group(2)}"

    norm = normalize_date(raw)
    parts = norm.split("-")
    if len(parts) == 3:
        y, m, d = parts
        return f"{NUM_TO_MONTH.get(m, m)} {int(d)}, {y}"
    if len(parts) == 2:
        y, m = parts
        return f"{NUM_TO_MONTH.get(m, m)} {y}"
    return raw


def span_bounds(
    start_val: Any, end_val: Any = None, single_val: Any = None
) -> tuple[str, str]:
    """Return (earliest_yyyy_mm_dd, latest_yyyy_mm_dd) for sorting and range checks."""
    if single_val is not None and start_val is None and end_val is None:
        lo = to_bound(single_val, is_end=False)
        hi = to_bound(single_val, is_end=True)
        return (lo or "0000-01-01"), (hi or "0000-01-01")

    s_raw = (
        ""
        if start_val is None
        else (
            start_val.strftime("%Y-%m-%d")
            if isinstance(start_val, (date, datetime))
            else str(start_val).strip()
        )
    )
    e_raw = (
        ""
        if end_val is None
        else (
            end_val.strftime("%Y-%m-%d")
            if isinstance(end_val, (date, datetime))
            else str(end_val).strip()
        )
    )

    range_match = re.match(r"^(\d{4})\s*[-–]\s*(\d{4})$", s_raw)
    if range_match:
        s_raw = range_match.group(1)
        if not e_raw:
            e_raw = range_match.group(2)

    lo = to_bound(s_raw, is_end=False) if s_raw else "0000-01-01"
    if e_raw and e_raw.lower() != "present":
        hi = to_bound(e_raw, is_end=True)
    elif s_raw:
        hi = "9999-12-31"
    else:
        hi = "0000-01-01"
    return lo, hi


def bounds_overlap(
    entry_lo: str,
    entry_hi: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> bool:
    if not start_date and not end_date:
        return True
    if entry_lo == "0000-01-01" and entry_hi == "0000-01-01":
        return False
    filter_lo = to_bound(start_date, is_end=False) if start_date else "0000-01-01"
    filter_hi = to_bound(end_date, is_end=True) if end_date else "9999-12-31"
    return entry_hi >= filter_lo and entry_lo <= filter_hi


def in_date_range(
    date_val: Any, start_date: str | None = None, end_date: str | None = None
) -> bool:
    if not start_date and not end_date:
        return True
    lo, hi = span_bounds(None, None, single_val=date_val)
    return bounds_overlap(lo, hi, start_date=start_date, end_date=end_date)


# In utilities.py
def entry_in_date_range(
    entry: dict[str, Any], start_date: str | None = None, end_date: str | None = None
) -> bool:
    if not start_date and not end_date:
        return True
    if (
        entry.get("date") is not None
        and entry.get("start_date") is None
        and entry.get("end_date") is None
    ):
        return in_date_range(
            entry.get("date"), start_date=start_date, end_date=end_date
        )
    lo, hi = span_bounds(entry.get("start_date"), entry.get("end_date"))
    return bounds_overlap(lo, hi, start_date=start_date, end_date=end_date)


def format_date_span(entry: dict[str, Any], open_end: str = "") -> str:
    start_raw = (
        ""
        if entry.get("start_date") is None
        else (
            entry["start_date"].strftime("%Y-%m-%d")
            if isinstance(entry["start_date"], (date, datetime))
            else str(entry["start_date"]).strip()
        )
    )
    end_raw = (
        ""
        if entry.get("end_date") is None
        else (
            entry["end_date"].strftime("%Y-%m-%d")
            if isinstance(entry["end_date"], (date, datetime))
            else str(entry["end_date"]).strip()
        )
    )

    start_tex = escape_latex(format_human_date(start_raw)) if start_raw else ""
    if not start_tex:
        return ""

    if re.match(r"^\d{4}\s*[-–]\s*\d{4}$", start_raw):
        return start_tex

    if end_raw and end_raw.lower() != "present":
        end_tex = escape_latex(format_human_date(end_raw))
        return f"{start_tex}--{end_tex}"

    suffix = escape_latex(open_end) if open_end else ""
    return f"{start_tex}--{suffix}" if suffix else f"{start_tex}--"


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


def render_items_with_divider(
    items: list[tuple[str, str]],
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    """Render (sort_date_yyyy_mm_dd, latex_item_str) tuples with optional date divider."""
    cutoff = to_bound(divide_date, is_end=False) if divide_date else None
    label = (
        divide_text
        if divide_text is not None
        else f"Prior to {escape_latex(divide_date)}"
    )
    divider_tex = rf"\noindent\hrulefill \ {label} \ \hrulefill\par"

    lines: list[str] = []
    divider_inserted = False
    in_list = False

    for entry_dt, item_tex in items:
        if (
            cutoff
            and not divider_inserted
            and entry_dt
            and entry_dt != "0000-01-01"
            and entry_dt < cutoff
        ):
            if in_list:
                lines.append(r"\end{itemize}")
                in_list = False
            lines.append(divider_tex)
            divider_inserted = True

        if not in_list:
            lines.append(r"\begin{itemize}")
            in_list = True

        lines.append(item_tex + "\n")

    if in_list:
        lines.append(r"\end{itemize}")

    return lines


def date_sort_key(entry: dict[str, Any]) -> str:
    raw = normalize_date(entry.get("date") or entry.get("start_date") or "")
    return f"{raw}-12-31"[:10] if raw else ""


# If you want to keep backward-compatible aliases in `utilities.py` while updating your `build_*.py` scripts, you can keep `format_date = normalize_date`, `human_date = format_human_date`, and `date_bounds = lambda e: span_bounds(e.get("start_date"), e.get("end_date"))` at the bottom so nothing breaks during a gradual refactor[cite: 22].
