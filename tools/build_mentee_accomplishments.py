from __future__ import annotations

import argparse
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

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

FORMAT_LABELS = {
    "oral": "Oral presentation",
    "poster": "Poster",
    "talk": "Talk",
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
    parts = s.split("-")
    if len(parts) == 3:
        y, m, d = parts
        month = MONTH_NAMES.get(m, m)
        return f"{month} {int(d)}, {y}"
    if len(parts) == 2:
        y, m = parts
        return f"{MONTH_NAMES.get(m, m)} {y}"
    return s


def date_sort_key(entry: dict[str, Any]) -> str:
    raw = format_date_val(entry.get("date") or entry.get("start_date") or "")
    return f"{raw}-12-31"[:10] if raw else ""


def in_date_range(
    entry: dict[str, Any], start_date: str | None = None, end_date: str | None = None
) -> bool:
    if not start_date and not end_date:
        return True
    raw = format_date_val(entry.get("date") or entry.get("start_date") or "")
    if not raw:
        return False
    lo = f"{start_date}-01-01"[:10] if start_date else "0000-01-01"
    hi = f"{end_date}-12-31"[:10] if end_date else "9999-12-31"
    entry_lo = f"{raw}-01-01"[:10]
    entry_hi = f"{raw}-12-31"[:10]
    return entry_hi >= lo and entry_lo <= hi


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

    date_str = format_date_val(award.get("date"))
    start_str = format_date_val(award.get("start_date"))
    end_str = format_date_val(award.get("end_date"))

    if date_str:
        date_tex = escape_latex(human_date(date_str))
    elif start_str or end_str:
        s_tex = escape_latex(human_date(start_str)) if start_str else ""
        e_tex = escape_latex(human_date(end_str)) if end_str else ""
        date_tex = f"{s_tex}--{e_tex}" if (s_tex and e_tex) else (s_tex or e_tex)
    else:
        date_tex = ""

    line = f"{mentee}, {title}"
    if extra:
        line += f" ({', '.join(extra)})"
    if date_tex:
        line += f", {date_tex}"
    return f"  \\cvlistitem{{{line}}}."


def format_presentation_item(pres: dict[str, Any]) -> str:
    mentee = escape_latex(pres.get("mentee", ""))
    title = escape_latex(pres.get("title", ""))
    event = escape_latex(pres.get("event", ""))
    location = escape_latex(pres.get("location", ""))
    date_tex = escape_latex(human_date(format_date_val(pres.get("date"))))

    raw_fmt = str(pres.get("format", "")).strip().lower()
    fmt_label = FORMAT_LABELS.get(raw_fmt, escape_latex(pres.get("format", "")))

    venue_parts = [p for p in (event, location, date_tex) if p]
    venue_str = ", ".join(venue_parts)

    line = f"{mentee}, ``{title}''"
    if fmt_label:
        line += f" [{escape_latex(fmt_label)}]"
    if venue_str:
        line += f". \\textit{{{venue_str}}}"
    return f"  \\cvlistitem{{{line}}}."


def build_latex(
    data: dict[str, Any],
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    awards = [
        a
        for a in (data.get("awards") or [])
        if isinstance(a, dict) and in_date_range(a, start_date, end_date)
    ]
    presentations = [
        p
        for p in (data.get("presentations") or [])
        if isinstance(p, dict) and in_date_range(p, start_date, end_date)
    ]

    awards.sort(key=date_sort_key, reverse=True)
    presentations.sort(key=date_sort_key, reverse=True)

    lines: list[str] = [
        "% Auto-generated from mentee_accomplishments.yaml",
        r"\section{Mentee Accomplishments}",
    ]

    if awards:
        lines.extend(["", r"\subsection{Awards and Fellowships}", r"\begin{itemize}"])
        for a in awards:
            lines.append(format_award_item(a))
        lines.append(r"\end{itemize}")

    if presentations:
        lines.extend(["", r"\subsection{Mentee Presentations}", r"\begin{itemize}"])
        for p in presentations:
            lines.append(format_presentation_item(p))
        lines.append(r"\end{itemize}")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX mentee accomplishments section."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../academic-data/mentoring/mentee_accomplishments.yaml"),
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
    args = parser.parse_args()

    with args.input.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    tex = build_latex(data, start_date=args.start_date, end_date=args.end_date)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex, encoding="utf-8")
    print(f"Wrote mentee accomplishments LaTeX to {args.output}")


if __name__ == "__main__":
    main()
