from __future__ import annotations

import argparse
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

PRESENTATION_FILES: list[tuple[str, str]] = [
    ("invited.yaml", "Invited Talks and Seminars"),
    ("contributed.yaml", "Contributed Presentations"),
    ("tutorials.yaml", "Tutorials and Short Courses"),
    ("software_demos.yaml", "Software Demonstrations"),
    ("posters.yaml", "Poster Presentations"),
]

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


def normalize_date_str(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (date, datetime)):
        return raw.strftime("%Y-%m-%d")

    s = str(raw).strip()
    if not s:
        return ""

    # Match "Month YYYY" (e.g., "January 2025")
    m = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if m:
        month_num = MONTH_TO_NUM.get(m.group(1).lower())
        if month_num:
            return f"{m.group(2)}-{month_num}"

    return s


def human_date(norm_date: str) -> str:
    s = norm_date.strip()
    if not s:
        return ""
    parts = s.split("-")
    if len(parts) == 3:
        y, m, d = parts
        month_name = NUM_TO_MONTH.get(m, m)
        return f"{month_name} {int(d)}, {y}"
    if len(parts) == 2:
        y, m = parts
        month_name = NUM_TO_MONTH.get(m, m)
        return f"{month_name} {y}"
    return s


def date_sort_key(norm_date: str) -> str:
    if not norm_date:
        return ""
    return f"{norm_date}-12-31"[:10]


def in_date_range(norm_date: str, start_date: str | None = None, end_date: str | None = None) -> bool:
    if not start_date and not end_date:
        return True
    if not norm_date:
        return False

    lo = f"{start_date}-01-01"[:10] if start_date else "0000-01-01"
    hi = f"{end_date}-12-31"[:10] if end_date else "9999-12-31"
    entry_lo = f"{norm_date}-01-01"[:10]
    entry_hi = f"{norm_date}-12-31"[:10]
    return entry_hi >= lo and entry_lo <= hi


def load_presentation_entries(
    pres_dir: Path,
    filename: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    path = pres_dir / filename
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as f:
        raw_data = yaml.safe_load(f) or []

    if not isinstance(raw_data, list):
        return []

    entries: list[dict[str, Any]] = []
    for item in raw_data:
        if not isinstance(item, dict):
            continue
        entry = dict(item)
        norm_dt = normalize_date_str(entry.get("date"))
        if not in_date_range(norm_dt, start_date, end_date):
            continue
        entry["_norm_date"] = norm_dt
        entries.append(entry)

    entries.sort(key=lambda e: date_sort_key(e["_norm_date"]), reverse=True)
    return entries


def format_presentation_item(entry: dict[str, Any], category: str) -> str:
    venue = escape_latex(entry.get("venue", ""))
    location = escape_latex(entry.get("location", ""))
    date_tex = escape_latex(human_date(entry.get("_norm_date", "")))

    if category == "software_demos.yaml":
        software = escape_latex(entry.get("software", ""))
        heading_part = f"\\textbf{{{software}}} demonstration" if software else "Software demonstration"
    else:
        title = escape_latex(entry.get("title", ""))
        heading_part = rf"``{title}''" if title else ""

    detail_str = rf"\textit{{{date_tex}}}\\{venue}\hfill\textit{{{location}}}"

    if heading_part and detail_str:
        return rf"  \cvlistitem{{{heading_part}\hfill{detail_str}}}"
    if heading_part:
        return rf"  \cvlistitem{{{heading_part}}}"
    return rf"  \cvlistitem{{{detail_str}}}"


def build_latex(
    pres_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    lines: list[str] = [
        "% Auto-generated from presentation YAML files",
        r"\section{Presented Work}",
    ]

    for filename, heading in PRESENTATION_FILES:
        entries = load_presentation_entries(
            pres_dir=pres_dir,
            filename=filename,
            start_date=start_date,
            end_date=end_date,
        )
        if not entries:
            continue

        lines.extend(["", rf"\subsection{{{escape_latex(heading)}}}", r"\begin{itemize}"])
        for entry in entries:
            lines.append(format_presentation_item(entry, filename) + "\n")
        lines.append(r"\end{itemize}")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LaTeX presentations section from YAML files.")
    parser.add_argument("--pres-dir", type=Path, default=Path("../academic-data/presentations"))
    parser.add_argument("--output", type=Path, default=Path("presentations.tex"))
    parser.add_argument("--start-date", default=None, help="Inclusive start date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    parser.add_argument("--end-date", default=None, help="Inclusive end date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    args = parser.parse_args()

    tex = build_latex(args.pres_dir, start_date=args.start_date, end_date=args.end_date)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex, encoding="utf-8")
    print(f"Wrote presentations LaTeX to {args.output}")


if __name__ == "__main__":
    main()