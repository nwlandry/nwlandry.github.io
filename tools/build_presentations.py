from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml

from utilities import (
    escape_latex,
    extract_year,
    format_date,
    human_date,
    in_date_range,
    normalize_date_str,
    to_bound,
)

PRESENTATION_FILES: list[tuple[str, str]] = [
    ("invited.yaml", "Invited Talks and Seminars"),
    ("contributed.yaml", "Contributed Presentations"),
    ("tutorials.yaml", "Tutorials and Short Courses"),
    ("software_demos.yaml", "Software Demonstrations"),
    ("posters.yaml", "Poster Presentations"),
]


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
        norm_dt = normalize_date_str(item.get("date"))
        if not in_date_range(norm_dt, start_date, end_date):
            continue
        entry = dict(item)
        entry["_norm_date"] = norm_dt
        entries.append(entry)

    entries.sort(
        key=lambda e: to_bound(e["_norm_date"], is_end=True) if e["_norm_date"] else "",
        reverse=True,
    )
    return entries


def format_presentation_item(entry: dict[str, Any], category: str) -> str:
    venue = escape_latex(entry.get("venue", ""))
    location = escape_latex(entry.get("location", ""))
    date_tex = escape_latex(human_date(entry.get("_norm_date", "")))

    if category == "software_demos.yaml":
        software = escape_latex(entry.get("software", ""))
        heading_part = f"{software} demonstration" if software else ""
    else:
        title = escape_latex(entry.get("title", ""))
        heading_part = rf"``{title}''" if title else ""

    detail_str = rf"\textit{{{date_tex}}}\\{venue}\hfill\textit{{{location}}}"

    if heading_part and detail_str:
        return rf"  \cvlistitem{{{heading_part}\hfill{detail_str}}}"
    if heading_part:
        return rf"  \cvlistitem{{{heading_part}}}"
    return rf"  \cvlistitem{{{detail_str}}}"


def render_entries_with_divider(
    entries: list[dict[str, Any]],
    category: str,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    cutoff = to_bound(divide_date, is_end=False) if divide_date else None
    label = (
        divide_text
        if divide_text is not None
        else f"Prior to {escape_latex(divide_date)}"
    )
    divider_tex = rf"\noindent\hrulefill {label}\hrulefill\par"

    lines: list[str] = []
    divider_inserted = False
    in_list = False

    for entry in entries:
        entry_dt = (
            to_bound(entry["_norm_date"], is_end=False)
            if entry.get("_norm_date")
            else ""
        )
        if cutoff and not divider_inserted and entry_dt and entry_dt < cutoff:
            if in_list:
                lines.append(r"\end{itemize}")
                in_list = False
            lines.append(divider_tex)
            divider_inserted = True

        if not in_list:
            lines.append(r"\begin{itemize}")
            in_list = True

        lines.append(format_presentation_item(entry, category) + "\n")

    if in_list:
        lines.append(r"\end{itemize}")

    return lines


def build_latex(
    pres_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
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

        lines.extend(["", rf"\subsection{{{escape_latex(heading)}}}"])
        lines.extend(
            render_entries_with_divider(
                entries,
                category=filename,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX presentations section from YAML files."
    )
    parser.add_argument(
        "--pres-dir", type=Path, default=Path("../academic-data/presentations")
    )
    parser.add_argument("--output", type=Path, default=Path("presentations.tex"))
    parser.add_argument(
        "--start-date",
        default=None,
        help="Inclusive start date (YYYY, YYYY-MM, or YYYY-MM-DD).",
    )
    parser.add_argument(
        "--end-date",
        default=None,
        help="Inclusive end date (YYYY, YYYY-MM, or YYYY-MM-DD).",
    )
    parser.add_argument(
        "--divide-date",
        default=None,
        help="Date to use as the cutoff for dividing presentations.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    args = parser.parse_args()

    tex = build_latex(
        args.pres_dir,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex, encoding="utf-8")
    print(f"Wrote presentations LaTeX to {args.output}")


if __name__ == "__main__":
    main()
