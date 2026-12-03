from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from utilities import (
    entry_in_date_range,
    escape_latex,
    format_date_span,
    format_notes,
    load_yaml,
    render_items_with_divider,
    span_bounds,
)

GROUP_HEADINGS = {
    "postdocs": "Postdoctoral Fellows",
    "phds": "Ph.D. Students",
    "masters": "Master's Students",
    "undergrads": "Undergraduate Students",
    "rotations": "Rotation Students",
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


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> str:
    raw = load_yaml(input_path)
    data = raw if isinstance(raw, dict) else {}

    if not data:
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
            and entry_in_date_range(e, start_date=start_date, end_date=end_date)
        ]
        if not filtered:
            continue

        filtered.sort(
            key=lambda e: span_bounds(e.get("start_date"), e.get("end_date"))[0],
            reverse=True,
        )
        rows = [
            (
                span_bounds(e.get("start_date"), e.get("end_date"))[0],
                format_mentee_item(e),
            )
            for e in filtered
        ]
        heading = GROUP_HEADINGS.get(group_key, group_key.replace("_", " ").title())
        lines.extend(["", rf"\subsection{{{escape_latex(heading)}}}"])
        lines.extend(
            render_items_with_divider(
                rows,
                divide_date=divide_date,
                divide_text=divide_text,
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
        default=Path("../../academic-data/mentoring/supervision.yaml"),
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
