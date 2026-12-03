from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from utilities import (
    entry_in_date_range,
    escape_latex,
    format_date_span,
    format_human_date,
    load_yaml,
    normalize_date,
    render_items_with_divider,
    span_bounds,
)


def _format_detail_item(detail: Any) -> str:
    if isinstance(detail, str):
        return escape_latex(detail.strip())

    if isinstance(detail, dict):
        parts: list[str] = []
        for k, v in detail.items():
            if v is None or v == "":
                continue
            key_str = str(k).replace("_", " ").strip().capitalize()
            val_str = escape_latex(v)
            if str(k).lower() == "dissertation":
                val_str = rf"``{val_str}''"
            parts.append(f"{escape_latex(key_str)}: {val_str}")
        return "; ".join(parts)

    return ""


def _format_education_item(entry: dict[str, Any], open_end: str = "Present") -> str:
    degree = escape_latex(entry.get("degree", ""))
    institution = escape_latex(entry.get("institution", ""))
    location = escape_latex(entry.get("location", ""))
    span = escape_latex(format_date_span(entry, open_end=open_end))

    meta_line = ", ".join(p for p in (institution, location, span) if p)
    if degree and meta_line:
        body = rf"\textbf{{{degree}}}\\{meta_line}"
    else:
        body = rf"\textbf{{{degree}}}" if degree else meta_line

    sub_lines: list[str] = []
    if entry.get("defense_date"):
        defense_fmt = format_human_date(normalize_date(entry["defense_date"]))
        if defense_fmt:
            sub_lines.append(f"Dissertation defended: {escape_latex(defense_fmt)}")

    for raw_detail in entry.get("details") or []:
        formatted = _format_detail_item(raw_detail)
        if formatted:
            sub_lines.append(formatted)

    if sub_lines:
        body += r"\\" + r"\textit{" + r"\\".join(sub_lines) + "}"

    return rf"  \cvlistitem{{{body}}}"


def build_latex(
    input_path: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    open_end: str = "Present",
) -> str:
    raw = load_yaml(input_path)
    if isinstance(raw, dict):
        entries = [v for v in raw.values() if isinstance(v, dict)]
    elif isinstance(raw, list):
        entries = [v for v in raw if isinstance(v, dict)]
    else:
        return ""

    matched = [
        e
        for e in entries
        if entry_in_date_range(e, start_date=start_date, end_date=end_date)
    ]
    if not matched:
        return ""

    # Sort newest completion/end first, falling back to start_date
    matched.sort(
        key=lambda e: (
            span_bounds(e.get("start_date"), e.get("end_date"))[1],
            span_bounds(e.get("start_date"), e.get("end_date"))[0],
        ),
        reverse=True,
    )
    rows = [
        (
            span_bounds(e.get("start_date"), e.get("end_date"))[1],
            _format_education_item(e, open_end=open_end),
        )
        for e in matched
    ]

    lines: list[str] = [
        "% Auto-generated from education.yaml",
        r"\section{Education}",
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
        description="Generate LaTeX education section from education.yaml."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../../academic-data/education.yaml"),
        help="Path to education.yaml.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("education.tex"),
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
        help="Date to use as the cutoff for dividing education entries.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    parser.add_argument(
        "--open-end",
        default="Present",
        help="Label for ongoing degrees without an end date (default: 'Present').",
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
    print(f"Wrote education LaTeX to {args.output}")


if __name__ == "__main__":
    main()
