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
    span_bounds,
    to_bound,
)

SECTION_TITLES: dict[str, str] = {
    "academic": "Academic",
    "industry": "Industry",
}


def _format_cventry(entry: dict[str, Any], open_end: str = "") -> str:
    if entry.get("period"):
        span = escape_latex(str(entry["period"]).strip())
    elif entry.get("date_label"):
        span = escape_latex(str(entry["date_label"]).strip())
    else:
        # format_date_span already calls escape_latex on formatted dates and open_end
        span = format_date_span(entry, open_end=open_end)

    title = escape_latex(entry.get("title") or entry.get("role") or "")
    institution = escape_latex(entry.get("institution", ""))
    location = escape_latex(entry.get("location", ""))

    notes = format_notes(entry.get("notes"))
    extra_arg = r"\\".join(notes) if notes else ""

    return (
        rf"\cventry{{{span}}}{{{title}}}"
        "\n"
        rf"{{{institution}}}{{{location}}}{{{extra_arg}}}\\"
    )


def _render_cventries_with_divider(
    rows: list[tuple[str, str]],
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    if not rows:
        return []

    if not divide_date:
        return [tex for _, tex in rows]

    cutoff = to_bound(divide_date, is_end=False)
    label = (
        divide_text
        if divide_text is not None
        else f"Prior to {escape_latex(divide_date)}"
    )
    divider_tex = rf"\noindent\hrulefill \ {label} \ \hrulefill\par"

    out: list[str] = []
    inserted = False
    for sort_key, tex in rows:
        if not inserted and sort_key and sort_key != "0000-01-01" and sort_key < cutoff:
            out.append("")
            out.append(divider_tex)
            out.append("")
            inserted = True
        out.append(tex)
    return out


def _build_subsection(
    entries: list[Any],
    heading: str,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    open_end: str = "",
) -> list[str]:
    matched = [
        e
        for e in entries
        if isinstance(e, dict)
        and entry_in_date_range(e, start_date=start_date, end_date=end_date)
    ]
    if not matched:
        return []

    matched.sort(
        key=lambda e: span_bounds(e.get("start_date"), e.get("end_date"))[0],
        reverse=True,
    )
    rows = [
        (
            span_bounds(e.get("start_date"), e.get("end_date"))[0],
            _format_cventry(e, open_end=open_end),
        )
        for e in matched
    ]

    out = ["", rf"\subsection{{{escape_latex(heading)}}}"]
    out.extend(
        _render_cventries_with_divider(
            rows,
            divide_date=divide_date,
            divide_text=divide_text,
        )
    )
    return out


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    open_end: str = "",
) -> str:
    data = load_yaml(input_path)
    if not isinstance(data, dict):
        return ""

    lines: list[str] = [
        "% Auto-generated from positions.yaml",
        r"\section{Positions}",
    ]

    for section_key, entries in data.items():
        if not isinstance(entries, list):
            continue
        key = str(section_key).lower()
        heading = SECTION_TITLES.get(key, str(section_key).replace("_", " ").title())
        lines.extend(
            _build_subsection(
                entries,
                heading=heading,
                start_date=start_date,
                end_date=end_date,
                divide_date=divide_date,
                divide_text=divide_text,
                open_end=open_end,
            )
        )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX positions section from positions.yaml."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../../academic-data/positions.yaml"),
        help="Path to positions.yaml.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("positions.tex"),
        help="Output .tex file path.",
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
        help="Date to use as the cutoff for dividing position entries.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    parser.add_argument(
        "--open-end",
        default="",
        help="Trailing label after '--' for open-ended positions (default: '' -> 'Month YYYY--').",
    )
    args = parser.parse_args()

    tex_content = build_latex(
        args.input,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
        open_end=args.open_end,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote positions LaTeX to {args.output}")


if __name__ == "__main__":
    main()
