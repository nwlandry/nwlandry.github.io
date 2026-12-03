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
    render_items_with_divider,
    span_bounds,
)

FORMAT_LABELS = {
    "oral": "Oral presentation",
    "poster": "Poster",
    "talk": "Talk",
}


def entry_sort_key(entry: dict[str, Any]) -> str:
    if (
        entry.get("date") is not None
        and entry.get("start_date") is None
        and entry.get("end_date") is None
    ):
        return span_bounds(None, None, single_val=entry.get("date"))[0]
    return span_bounds(entry.get("start_date"), entry.get("end_date"))[0]


def format_award_item(award: dict[str, Any]) -> str:
    mentee = escape_latex(award.get("mentee", ""))
    title = escape_latex(award.get("title", ""))

    extra: list[str] = []
    if award.get("institution"):
        extra.append(escape_latex(award["institution"]))
    if award.get("event"):
        extra.append(escape_latex(award["event"]))
    if award.get("nominated_by"):
        extra.append(f"nominated by {escape_latex(award['nominated_by'])}")

    if award.get("date") is not None:
        date_tex = escape_latex(format_human_date(award.get("date")))
    else:
        date_tex = format_date_span(award)

    line = f"{mentee}, {title}"
    if extra:
        line += f" ({', '.join(extra)})"
    if date_tex:
        line += f", {date_tex}"
    return rf"  \cvlistitem{{{line}.}}"


def format_presentation_item(pres: dict[str, Any]) -> str:
    mentee = escape_latex(pres.get("mentee", ""))
    title = escape_latex(pres.get("title", ""))
    event = escape_latex(pres.get("event", ""))
    location = escape_latex(pres.get("location", ""))
    date_tex = escape_latex(format_human_date(pres.get("date")))

    raw_fmt = str(pres.get("format", "")).strip().lower()
    fmt_label = FORMAT_LABELS.get(raw_fmt, escape_latex(pres.get("format", "")))

    venue_parts = [p for p in (event, location, date_tex) if p]
    venue_str = ", ".join(venue_parts)

    line = f"{mentee}, ``{title}''"
    if fmt_label:
        line += f" [{escape_latex(fmt_label)}]"
    if venue_str:
        line += rf". \textit{{{venue_str}}}"
    return rf"  \cvlistitem{{{line}.}}"


def build_latex(
    data: dict[str, Any],
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> str:
    awards = [
        a
        for a in (data.get("awards") or [])
        if isinstance(a, dict) and entry_in_date_range(a, start_date, end_date)
    ]
    presentations = [
        p
        for p in (data.get("presentations") or [])
        if isinstance(p, dict) and entry_in_date_range(p, start_date, end_date)
    ]

    awards.sort(key=entry_sort_key, reverse=True)
    presentations.sort(key=entry_sort_key, reverse=True)

    lines: list[str] = [
        "% Auto-generated from mentee_accomplishments.yaml",
        r"\section{Mentee Accomplishments}",
    ]

    if awards:
        award_rows = [(entry_sort_key(a), format_award_item(a)) for a in awards]
        lines.extend(["", r"\subsection{Awards and Fellowships}"])
        lines.extend(
            render_items_with_divider(
                award_rows,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )

    if presentations:
        pres_rows = [
            (entry_sort_key(p), format_presentation_item(p)) for p in presentations
        ]
        lines.extend(["", r"\subsection{Mentee Presentations}"])
        lines.extend(
            render_items_with_divider(
                pres_rows,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX mentee accomplishments section."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../../academic-data/mentoring/mentee_accomplishments.yaml"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("mentee_accomplishments.tex")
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
        help="Date to use as the cutoff for dividing mentee accomplishments.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    args = parser.parse_args()

    raw = load_yaml(args.input)
    data = raw if isinstance(raw, dict) else {}

    tex = build_latex(
        data,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex, encoding="utf-8")
    print(f"Wrote mentee accomplishments LaTeX to {args.output}")


if __name__ == "__main__":
    main()
