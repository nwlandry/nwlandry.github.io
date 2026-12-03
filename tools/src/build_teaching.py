from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from utilities import (
    bounds_overlap,
    escape_latex,
    format_date_span,
    format_human_date,
    load_yaml,
    normalize_date,
    render_items_with_divider,
    span_bounds,
)

SECTIONS = [
    ("courses.yaml", "Courses Taught", ("role", "institution", "location"), "", False),
    ("guest_lectures.yaml", "Guest Lectures", ("institution",), "", True),
    (
        "professional_development.yaml",
        "Teaching Professional Development",
        ("program", "institution", "location"),
        "",
        False,
    ),
]


def _code_title(code: Any, title: Any, quote_title: bool = False) -> str:
    c = escape_latex(code) if code else ""
    t = escape_latex(title) if title else ""
    if t and quote_title:
        t = rf"``{t}''"
    return f"{c}: {t}" if (c and t) else (t or c)


def _sub_row(
    sub: dict[str, Any],
    quote_title: bool,
    start_date: str | None,
    end_date: str | None,
    include_reqs: bool,
) -> tuple[str, str] | None:
    if "terms" in sub:
        terms = [
            t
            for t in (sub.get("terms") or [])
            if not (start_date or end_date)
            or bounds_overlap(*span_bounds(None, None, t), start_date, end_date)
        ]
        if not terms:
            return None
        sort_dt = span_bounds(None, None, terms[0])[0]
        meta = ", ".join(escape_latex(t) for t in terms if t)
    elif "date" in sub:
        lo, hi = span_bounds(None, None, sub.get("date"))
        if not bounds_overlap(lo, hi, start_date, end_date):
            return None
        sort_dt = lo
        meta = escape_latex(format_human_date(normalize_date(sub.get("date"))))
    else:
        lo, hi = span_bounds(sub.get("start_date"), sub.get("end_date"))
        if not bounds_overlap(lo, hi, start_date, end_date):
            return None
        sort_dt = hi if hi != "9999-12-31" else lo
        meta = format_date_span(sub, open_end="")

    label = _code_title(sub.get("code"), sub.get("title"), quote_title=quote_title)
    line = f"{label} ({meta})" if (label and meta) else (label or meta)
    if include_reqs and isinstance(sub.get("requirements"), list):
        reqs = "; ".join(escape_latex(r) for r in sub["requirements"] if r)
        if reqs:
            line += f" -- {reqs}"
    return (sort_dt, line) if line else None


def build_section(
    teaching_dir: Path,
    filename: str,
    heading: str,
    header_fields: tuple[str, ...],
    open_end: str,
    quote_title: bool,
    start_date: str | None,
    end_date: str | None,
    divide_date: str | None,
    divide_text: str | None,
    include_reqs: bool,
) -> list[str]:
    data = load_yaml(teaching_dir / filename)
    if not isinstance(data, list):
        return []

    rows: list[tuple[str, str]] = []
    for block in data:
        if not isinstance(block, dict):
            continue
        lo, hi = span_bounds(block.get("start_date"), block.get("end_date"))
        span = format_date_span(block, open_end=open_end)

        parts: list[str] = []
        if block.get("code") or block.get("title"):
            parts.append(_code_title(block.get("code"), block.get("title")))
        parts.extend(
            escape_latex(block.get(k, "")) for k in header_fields if block.get(k)
        )
        if span:
            parts.append(span)
        header = ", ".join(p for p in parts if p)

        subs = [
            r
            for sub in (block.get("items") or [])
            if isinstance(sub, dict)
            and (r := _sub_row(sub, quote_title, start_date, end_date, include_reqs))
        ]
        has_dates = lo != "0000-01-01" or hi != "0000-01-01"
        if not subs and (
            not has_dates or not bounds_overlap(lo, hi, start_date, end_date)
        ):
            continue

        subs.sort(key=lambda x: x[0], reverse=True)
        body = header + (
            r"\\" + r"\textit{" + r"\\".join(x[1] for x in subs) + "}" if subs else ""
        )
        rows.append((subs[0][0] if subs else lo, rf"  \cvlistitem{{{body}}}"))

    if not rows:
        return []
    rows.sort(key=lambda r: r[0], reverse=True)
    return ["", rf"\subsection{{{escape_latex(heading)}}}"] + render_items_with_divider(
        rows, divide_date=divide_date, divide_text=divide_text
    )


def build_latex(
    teaching_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    include_requirements: bool = False,
) -> str:
    lines = ["% Auto-generated from teaching YAML files", r"\section{Teaching}"]
    for filename, heading, header_fields, open_end, quote_title in SECTIONS:
        lines.extend(
            build_section(
                teaching_dir,
                filename,
                heading,
                header_fields,
                open_end,
                quote_title,
                start_date,
                end_date,
                divide_date,
                divide_text,
                include_requirements,
            )
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX teaching section from YAML files."
    )
    parser.add_argument(
        "--teaching-dir", type=Path, default=Path("../../academic-data/teaching")
    )
    parser.add_argument("--output", type=Path, default=Path("teaching.tex"))
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--divide-date", default=None)
    parser.add_argument("--divide-text", default=None)
    parser.add_argument("--include-requirements", action="store_true")
    args = parser.parse_args()

    tex = build_latex(
        args.teaching_dir,
        args.start_date,
        args.end_date,
        args.divide_date,
        args.divide_text,
        args.include_requirements,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex, encoding="utf-8")
    print(f"Wrote teaching LaTeX to {args.output}")


if __name__ == "__main__":
    main()
