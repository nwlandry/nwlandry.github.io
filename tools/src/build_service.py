from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from utilities import (
    bounds_overlap,
    escape_latex,
    extract_year,
    format_date_span,
    format_human_date,
    format_notes,
    load_yaml,
    normalize_date,
    render_items_with_divider,
    span_bounds,
)

REVIEW_CATEGORY_LABELS = {
    "journals": "Journals",
    "books": "Books",
    "conferences": "Conferences",
    "grants": "Grants",
}


def _entry_bounds_and_label(entry: dict[str, Any]) -> tuple[str, str, str]:
    """Return (sort_lo, filter_hi, formatted_date_str) for an entry or sub-item."""
    if "terms" in entry:
        terms = [t for t in (entry.get("terms") or []) if t]
        if not terms:
            return "0000-01-01", "0000-01-01", ""
        bounds = [span_bounds(None, None, t) for t in terms]
        lo = min(b[0] for b in bounds)
        hi = max(b[1] for b in bounds)
        return lo, hi, ", ".join(escape_latex(t) for t in terms)

    if entry.get("date") is not None:
        lo, hi = span_bounds(None, None, entry.get("date"))
        return (
            lo,
            hi,
            escape_latex(format_human_date(normalize_date(entry.get("date")))),
        )

    lo, hi = span_bounds(entry.get("start_date"), entry.get("end_date"))
    return lo, hi, format_date_span(entry)


def _format_subitem(
    sub: dict[str, Any],
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, str] | None:
    lo, hi, dt_str = _entry_bounds_and_label(sub)
    if not bounds_overlap(lo, hi, start_date, end_date):
        return None

    loc = escape_latex(sub.get("location", ""))
    notes = format_notes(sub.get("notes"))
    line = ", ".join(p for p in (loc, dt_str) if p)
    if notes:
        note_str = "; ".join(notes)
        line = f"{line} ({note_str})" if line else note_str
    return (lo, line) if line else None


def _build_entries_section(
    entries: list[Any],
    heading: str,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    rows: list[tuple[str, str]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue

        lo, hi, dt_str = _entry_bounds_and_label(entry)
        subs: list[tuple[str, str]] = []
        for sub in entry.get("items") or []:
            if isinstance(sub, dict):
                parsed = _format_subitem(sub, start_date=start_date, end_date=end_date)
                if parsed:
                    subs.append(parsed)

        if entry.get("items"):
            if not subs:
                continue
        elif not bounds_overlap(lo, hi, start_date, end_date):
            continue

        subs.sort(key=lambda x: x[0], reverse=True)
        sort_dt = subs[0][0] if subs else lo

        title = escape_latex(entry.get("title", ""))
        role = escape_latex(entry.get("role", ""))
        inst = escape_latex(entry.get("institution", ""))
        loc = escape_latex(entry.get("location", ""))

        header = ", ".join(p for p in (title, role, inst, loc, dt_str) if p)
        notes = format_notes(entry.get("notes"))
        if notes:
            header += f" ({'; '.join(notes)})"

        body = header
        if subs:
            body += r"\\" + r"\textit{" + r"\\".join(line for _, line in subs) + "}"

        rows.append((sort_dt, rf"  \cvlistitem{{{body}}}"))

    if not rows:
        return []

    rows.sort(key=lambda r: r[0], reverse=True)
    return ["", rf"\subsection{{{escape_latex(heading)}}}"] + render_items_with_divider(
        rows, divide_date=divide_date, divide_text=divide_text
    )


def _normalize_review_item(category: str, raw_item: Any) -> dict[str, Any] | None:
    if isinstance(raw_item, str):
        venue = raw_item.strip()
        return (
            {"category": category, "venue": venue, "norm_date": "", "lo": "", "hi": ""}
            if venue
            else None
        )

    if not isinstance(raw_item, dict):
        return None

    venue = str(
        raw_item.get("venue") or raw_item.get("title") or raw_item.get("name") or ""
    ).strip()
    if not venue:
        return None

    norm_dt = (
        normalize_date(raw_item.get("date")) if raw_item.get("date") is not None else ""
    )
    lo, hi = span_bounds(None, None, norm_dt) if norm_dt else ("", "")
    return {
        "category": category,
        "venue": venue,
        "norm_date": norm_dt,
        "lo": lo,
        "hi": hi,
    }


def _format_year_review_row(
    year: str, cat_items: dict[str, list[dict[str, Any]]], detailed: bool
) -> tuple[str, str]:
    total = sum(len(v) for v in cat_items.values())
    year_tex = escape_latex(year)

    breakdown_parts: list[str] = []
    for cat, items in cat_items.items():
        if not items:
            continue
        label = escape_latex(
            REVIEW_CATEGORY_LABELS.get(cat, cat.replace("_", " ").title())
        )
        venue_counts = Counter(it["venue"] for it in items)
        venue_strs = [
            f"{escape_latex(v)} ({c})" if c > 1 else escape_latex(v)
            for v, c in venue_counts.most_common()
        ]
        if detailed:
            breakdown_parts.append(f"{label} [{len(items)}]: {', '.join(venue_strs)}")
        else:
            breakdown_parts.append(f"{label} ({len(items)}): {', '.join(venue_strs)}")

    header = f"{year_tex} ({total} {'review' if total == 1 else 'reviews'})"
    if not breakdown_parts:
        tex = rf"  \cvlistitem{{{header}}}"
    elif detailed:
        detail_tex = r"\\".join(rf"\textit{{{part}}}" for part in breakdown_parts)
        tex = rf"  \cvlistitem{{{header}\\{detail_tex}}}"
    else:
        tex = rf"  \cvlistitem{{{header}: {'; '.join(breakdown_parts)}}}"

    return (f"{year}-12-31", tex)


def _build_peer_review_section(
    data: Any,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    by_year: bool = True,
    detailed: bool = False,
    include_undated: bool = False,
) -> list[str]:
    if not isinstance(data, dict):
        return []

    dated_items: list[dict[str, Any]] = []
    undated_by_cat: dict[str, list[str]] = defaultdict(list)

    for category, raw_list in data.items():
        if not isinstance(raw_list, list):
            continue
        cat_key = str(category)
        for raw_item in raw_list:
            item = _normalize_review_item(cat_key, raw_item)
            if not item:
                continue
            if not item["norm_date"]:
                undated_by_cat[cat_key].append(item["venue"])
                continue
            if bounds_overlap(item["lo"], item["hi"], start_date, end_date):
                dated_items.append(item)

    out: list[str] = []

    if by_year:
        by_year_map: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for item in dated_items:
            yr = extract_year(item["norm_date"]) or item["norm_date"][:4]
            by_year_map[yr][item["category"]].append(item)

        if by_year_map:
            sorted_years = sorted(by_year_map.keys(), reverse=True)
            rows = [
                _format_year_review_row(yr, by_year_map[yr], detailed=detailed)
                for yr in sorted_years
            ]
            out.extend(["", r"\subsection{Peer Review by Year}"])
            out.extend(
                render_items_with_divider(
                    rows, divide_date=divide_date, divide_text=divide_text
                )
            )

        if include_undated and undated_by_cat:
            undated_lines: list[str] = []
            for cat, venues in undated_by_cat.items():
                label = escape_latex(
                    REVIEW_CATEGORY_LABELS.get(cat, cat.replace("_", " ").title())
                )
                venue_tex = ", ".join(escape_latex(v) for v in venues)
                undated_lines.append(
                    rf"  \cvlistitem{{\textbf{{{label}:}} {venue_tex}}}"
                )
            if undated_lines:
                out.extend(
                    [
                        "",
                        r"\subsection{Additional Peer Review Venues (Undated)}",
                        r"\begin{itemize}",
                        *undated_lines,
                        r"\end{itemize}",
                    ]
                )
        return out

    grouped_lines: list[str] = []
    for category, raw_list in data.items():
        if not isinstance(raw_list, list):
            continue
        cat_key = str(category)
        venues: list[str] = []
        for raw_item in raw_list:
            item = _normalize_review_item(cat_key, raw_item)
            if not item:
                continue
            if item["norm_date"]:
                if not bounds_overlap(item["lo"], item["hi"], start_date, end_date):
                    continue
                venues.append(item["venue"])
            elif include_undated or not (start_date or end_date):
                venues.append(item["venue"])

        if venues:
            label = escape_latex(
                REVIEW_CATEGORY_LABELS.get(cat_key, cat_key.replace("_", " ").title())
            )
            counts = Counter(venues)
            venue_strs = [
                f"{escape_latex(v)} ({c})" if c > 1 else escape_latex(v)
                for v, c in counts.items()
            ]
            grouped_lines.append(
                rf"  \cvlistitem{{\textbf{{{label}:}} {', '.join(venue_strs)}}}"
            )

    if not grouped_lines:
        return []
    return [
        "",
        r"\subsection{Peer Review}",
        r"\begin{itemize}",
        *grouped_lines,
        r"\end{itemize}",
    ]


def build_latex(
    service_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    peer_review_by_year: bool = True,
    detailed_reviews: bool = False,
    include_undated: bool = False,
) -> str:
    lines: list[str] = [
        "% Auto-generated from service YAML files",
        r"\section{Service and Leadership}",
    ]

    conf_data = load_yaml(service_dir / "conferences.yaml")
    if isinstance(conf_data, dict):
        lines.extend(
            _build_entries_section(
                conf_data.get("conferences_organized") or [],
                "Conferences and Workshops Organized",
                start_date=start_date,
                end_date=end_date,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )
        lines.extend(
            _build_entries_section(
                conf_data.get("program_committees") or [],
                "Program Committees",
                start_date=start_date,
                end_date=end_date,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )

    for filename, heading in (
        ("leadership.yaml", "Leadership"),
        ("committees.yaml", "Committees"),
        ("dmp_second_reader.yaml", "Distinguished Majors Program Second Reader"),
    ):
        data = load_yaml(service_dir / filename)
        if isinstance(data, list):
            lines.extend(
                _build_entries_section(
                    data,
                    heading,
                    start_date=start_date,
                    end_date=end_date,
                    divide_date=divide_date,
                    divide_text=divide_text,
                )
            )

    lines.extend(
        _build_peer_review_section(
            load_yaml(service_dir / "peer_review.yaml"),
            start_date=start_date,
            end_date=end_date,
            divide_date=divide_date,
            divide_text=divide_text,
            by_year=peer_review_by_year,
            detailed=detailed_reviews,
            include_undated=include_undated,
        )
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX service section from YAML files."
    )
    parser.add_argument(
        "--service-dir",
        type=Path,
        default=Path("../../academic-data/service"),
        help="Directory containing service YAML files.",
    )
    parser.add_argument("--output", type=Path, default=Path("service.tex"))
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
        help="Date to use as the cutoff for dividing service entries.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    parser.add_argument(
        "--no-peer-review-by-year",
        action="store_true",
        help="Group peer review solely by category rather than breaking out by year.",
    )
    parser.add_argument(
        "--detailed-reviews",
        action="store_true",
        help="Include per-venue counts within each year when peer review is broken out by year.",
    )
    parser.add_argument(
        "--include-undated",
        action="store_true",
        help="Include undated review entries when date filters or yearly breakdown are used.",
    )
    args = parser.parse_args()

    tex_content = build_latex(
        args.service_dir,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
        peer_review_by_year=not args.no_peer_review_by_year,
        detailed_reviews=args.detailed_reviews,
        include_undated=args.include_undated,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote service LaTeX to {args.output}")


if __name__ == "__main__":
    main()
