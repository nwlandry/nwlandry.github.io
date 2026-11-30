from __future__ import annotations

import argparse
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

GROUP_HEADINGS = {
    "postdocs": "Postdoctoral Fellows",
    "phds": "Ph.D. Students",
    "Master's Students": "Master's Students",
    "undergrads": "Undergraduate Students",
    "Rotation students": "Rotation Students",
}

MONTH_NAMES = {
    "01": "January",
    "02": "February",
    "03": "March",
    "04": "April",
    "05": "May",
    "06": "June",
    "07": "July",
    "08": "August",
    "09": "September",
    "10": "October",
    "11": "November",
    "12": "December",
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


def format_date_val(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def human_date(date_str: str) -> str:
    s = date_str.strip()
    if not s:
        return ""
    # Handle combined start range like "2022-2024"
    range_match = re.match(r"^(\d{4})\s*[-–]\s*(\d{4})$", s)
    if range_match:
        return f"{range_match.group(1)}--{range_match.group(2)}"

    parts = s.split("-")
    if len(parts) == 3:
        y, m, d = parts
        return f"{MONTH_NAMES.get(m, m)} {y}"
    if len(parts) == 2:
        y, m = parts
        return f"{MONTH_NAMES.get(m, m)} {y}"
    return s


def date_bounds(entry: dict[str, Any]) -> tuple[str, str]:
    """Return (earliest_yyyy_mm_dd, latest_yyyy_mm_dd) for filtering and sorting."""
    start_raw = format_date_val(entry.get("start_date"))
    end_raw = format_date_val(entry.get("end_date"))

    # Handle start_date written as "YYYY-YYYY"
    range_match = re.match(r"^(\d{4})\s*[-–]\s*(\d{4})$", start_raw)
    if range_match:
        start_raw = range_match.group(1)
        if not end_raw:
            end_raw = range_match.group(2)

    lo = f"{start_raw}-01-01"[:10] if start_raw else "0000-01-01"
    if end_raw:
        hi = f"{end_raw}-12-31"[:10]
    elif start_raw:
        hi = "9999-12-31"
    else:
        hi = "0000-01-01"
    return lo, hi


def overlaps_range(entry: dict[str, Any], start_date: str | None = None, end_date: str | None = None) -> bool:
    if not start_date and not end_date:
        return True
    entry_lo, entry_hi = date_bounds(entry)
    filter_lo = f"{start_date}-01-01"[:10] if start_date else "0000-01-01"
    filter_hi = f"{end_date}-12-31"[:10] if end_date else "9999-12-31"
    return entry_hi >= filter_lo and entry_lo <= filter_hi


def format_date_span(entry: dict[str, Any]) -> str:
    start_raw = format_date_val(entry.get("start_date"))
    end_raw = format_date_val(entry.get("end_date"))

    start_tex = escape_latex(human_date(start_raw)) if start_raw else ""
    if not start_tex:
        return ""

    # If start_raw already encoded a year span like "2022-2024", avoid duplicating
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
                if v in (None, ""):
                    continue
                label = str(k).replace("_", " ").capitalize()
                formatted.append(f"{escape_latex(label)}: {escape_latex(v)}")
    return formatted


def format_mentee_item(entry: dict[str, Any]) -> str:
    name = escape_latex(entry.get("name", ""))
    institution = escape_latex(entry.get("institution", ""))
    span = format_date_span(entry)
    notes = format_notes(entry.get("notes"))

    parts: list[str] = [f"{name}"]
    if institution:
        parts.append(escape_latex(institution))
    if span:
        parts.append(span)

    line = ", ".join(parts)
    if notes:
        line += r"\\" + r"\textit{" + r"\\".join(notes) + "}"

    return r"  \cvlistitem{" + line + r"}"


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    with input_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if not isinstance(data, dict):
        return ""

    lines: list[str] = [
        "% Auto-generated from supervision.yaml",
        r"\section{Mentoring and Supervision}",
    ]

    for group_key, raw_entries in data.items():
        if not isinstance(raw_entries, list):
            continue
        filtered = [
            e for e in raw_entries
            if isinstance(e, dict) and overlaps_range(e, start_date=start_date, end_date=end_date)
        ]
        if not filtered:
            continue

        # Sort most recent start date first
        filtered.sort(key=lambda e: date_bounds(e)[0], reverse=True)

        heading = GROUP_HEADINGS.get(group_key, group_key.replace("_", " ").title())
        lines.extend(["", rf"\subsection{{{escape_latex(heading)}}}", r"\begin{itemize}"])
        for entry in filtered:
            lines.append(format_mentee_item(entry) + "\n")
        lines.append(r"\end{itemize}")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LaTeX mentees/supervision section from YAML.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../academic-data/mentoring/supervision.yaml"),
        help="Path to supervision.yaml",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("mentees.tex"),
        help="Output .tex file path",
    )
    parser.add_argument("--start-date", default=None, help="Inclusive start date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    parser.add_argument("--end-date", default=None, help="Inclusive end date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    args = parser.parse_args()

    tex_content = build_latex(args.input, start_date=args.start_date, end_date=args.end_date)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote mentees LaTeX to {args.output}")


if __name__ == "__main__":
    main()