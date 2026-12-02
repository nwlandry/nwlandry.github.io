from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml

from utilities import (
    date_bounds,
    escape_latex,
    format_date_span,
    format_notes,
    overlaps_range,
    to_bound,
)

GROUP_HEADINGS = {
    "postdocs": "Postdoctoral Fellows",
    "phds": "Ph.D. Students",
    "masters": "Master's Students",
    "undergrads": "Undergraduate Students",
    "rotations": "Rotation Students",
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


def format_mentee_item(entry: dict[str, Any]) -> str:
    name = escape_latex(entry.get("name", ""))
    institution = escape_latex(entry.get("institution", ""))
    span = format_date_span(entry)
    notes = format_notes(entry.get("notes"))

    parts = [p for p in (name, institution, span) if p]
    line = ", ".join(parts)
    if notes:
        line += r"\\" + r"\textit{" + r"\\".join(notes) + "}"

    return rf"  \cvlistitem{{{line}}}"


def render_entries_with_divider(
    entries: list[dict[str, Any]],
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
        entry_dt = date_bounds(entry)[0]
        if (
            cutoff
            and not divider_inserted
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

        lines.append(format_mentee_item(entry) + "\n")

    if in_list:
        lines.append(r"\end{itemize}")

    return lines


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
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
            e
            for e in raw_entries
            if isinstance(e, dict)
            and overlaps_range(e, start_date=start_date, end_date=end_date)
        ]
        if not filtered:
            continue

        filtered.sort(key=lambda e: date_bounds(e)[0], reverse=True)
        heading = GROUP_HEADINGS.get(group_key, group_key.replace("_", " ").title())
        lines.extend(["", rf"\subsection{{{escape_latex(heading)}}}"])
        lines.extend(
            render_entries_with_divider(
                filtered, divide_date=divide_date, divide_text=divide_text
            )
        )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX mentees/supervision section from YAML."
    )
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
        help="Date to use as the cutoff for dividing supervision entries.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    args = parser.parse_args()

    tex_content = build_latex(
        args.input,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote mentees LaTeX to {args.output}")


if __name__ == "__main__":
    main()
