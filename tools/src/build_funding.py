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


def format_funding_item(entry: dict[str, Any]) -> str:
    role = rf"\textbf{{{escape_latex(entry.get("role", ""))}}}"
    funder = escape_latex(entry.get("funder", ""))
    url = str(entry.get("url", "")).strip()
    if funder and url:
        funder = rf"\href{{{url}}}{{{funder}}}"

    title = escape_latex(entry.get("title", ""))
    title_tex = rf"``{title}''" if title else ""
    amount = escape_latex(entry.get("amount", ""))
    span = format_date_span(entry)

    header_parts = [p for p in (funder, role, amount, span) if p]
    header = ", ".join(header_parts)

    body = f"{header}: {title_tex}" if (header and title_tex) else (header or title_tex)

    notes = format_notes(entry.get("notes"))
    if entry.get("pi_note"):
        notes.insert(0, escape_latex(entry["pi_note"]))
    if notes:
        body += r"\\" + r"\textit{" + r"\\".join(notes) + "}"

    return rf"  \cvlistitem{{{body}}}"


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> str:
    raw = load_yaml(input_path)
    if isinstance(raw, dict):
        entries = [v for v in raw.values() if isinstance(v, dict)]
    elif isinstance(raw, list):
        entries = [v for v in raw if isinstance(v, dict)]
    else:
        return ""

    filtered = [
        e
        for e in entries
        if entry_in_date_range(e, start_date=start_date, end_date=end_date)
    ]
    if not filtered:
        return ""

    filtered.sort(
        key=lambda e: span_bounds(e.get("start_date"), e.get("end_date"))[0],
        reverse=True,
    )
    rows = [
        (
            span_bounds(e.get("start_date"), e.get("end_date"))[0],
            format_funding_item(e),
        )
        for e in filtered
    ]

    lines: list[str] = [
        "% Auto-generated from funding.yaml",
        "% Requires \\usepackage[hidelinks]{hyperref}",
        r"\section{Funding}",
    ]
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
        description="Generate LaTeX funding section from YAML."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../../academic-data/funding.yaml"),
        help="Path to funding.yaml",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("funding.tex"),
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
        help="Date to use as the cutoff for dividing funding entries.",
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
    print(f"Wrote funding LaTeX to {args.output}")


if __name__ == "__main__":
    main()
