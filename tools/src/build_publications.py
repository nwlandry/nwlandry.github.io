from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from utilities import (
    escape_latex,
    extract_year,
    in_date_range,
    load_yaml,
    normalize_date,
    render_items_with_divider,
    to_bound,
)

CONTRIBUTION_SYMBOLS = {"trainee": "$*$", "equal": r"$\dagger$"}

PUBLICATION_FILES = [
    "articles.yaml",
    "chapters.yaml",
    "conference_proceedings.yaml",
    "other.yaml",
    "preprints.yaml",
    "theses.yaml",
]

CATEGORY_HEADINGS = {
    "articles": "Refereed Journal Articles",
    "chapters": "Book Chapters",
    "conference_proceedings": "Conference Proceedings",
    "other": "Other Publications",
    "preprints": "Preprints \\& In Preparation Manuscripts",
    "theses": "Theses",
}


def load_category_entries(
    pub_dir: Path,
    filename: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    raw_data = load_yaml(pub_dir / filename)
    if not isinstance(raw_data, dict):
        return []

    entries: list[dict[str, Any]] = []
    for raw in raw_data.values():
        if not isinstance(raw, dict):
            continue
        entry = dict(raw)
        entry["date"] = normalize_date(entry.get("date"))
        if in_date_range(entry["date"], start_date, end_date):
            entries.append(entry)

    entries.sort(key=lambda e: e.get("date", ""), reverse=True)
    return entries


def format_authors_latex(
    authors: list[Any], highlight_name: str = "Nicholas W. Landry"
) -> str:
    formatted: list[str] = []
    for author in authors:
        name = author["name"] if isinstance(author, dict) else str(author)
        escaped = escape_latex(name)
        if name == highlight_name:
            escaped = rf"\textbf{{{escaped}}}"
        if isinstance(author, dict):
            roles = author.get("roles")
            if roles == "trainee" or (isinstance(roles, list) and "trainee" in roles):
                escaped += CONTRIBUTION_SYMBOLS["trainee"]
            notes = author.get("notes")
            if notes == "equal" or (isinstance(notes, list) and "equal" in notes):
                escaped += CONTRIBUTION_SYMBOLS["equal"]
        formatted.append(escaped)

    if len(formatted) <= 1:
        return formatted[0] if formatted else ""
    if len(formatted) == 2:
        return f"{formatted[0]} and {formatted[1]}"
    return f"{', '.join(formatted[:-1])}, and {formatted[-1]}"


def entry_to_latex_item(
    entry: dict[str, Any], include_contribution: bool = False
) -> str:
    authors_tex = format_authors_latex(entry.get("authors", []))
    title_tex = escape_latex(entry.get("title", ""))
    year_tex = escape_latex(extract_year(entry.get("date", "")))

    details: list[str] = [
        (
            rf"\textit{{{escape_latex(entry['venue'])}}} ({year_tex})."
            if entry.get("venue")
            else f"Preprint ({year_tex})."
        )
    ]
    if entry.get("thesis"):
        details.append(f"{escape_latex(entry['thesis'])} thesis")
    if entry.get("doi"):
        doi_str = str(entry["doi"])
        details.append(
            rf"\\DOI: \href{{https://doi.org/{doi_str}}}{{{escape_latex(doi_str)}}}"
        )
    elif entry.get("published_url"):
        url_str = str(entry["published_url"])
        details.append(rf"\\\href{{{url_str}}}{{link}}")
    if entry.get("id"):
        id_str = str(entry["id"])
        if entry.get("preprint"):
            details.append(rf"\\\href{{{entry['preprint']}}}{{{escape_latex(id_str)}}}")
        else:
            details.append(escape_latex(id_str))

    body = f"{authors_tex}, ``{title_tex}'', {' '.join(details)}"
    if include_contribution and entry.get("contribution"):
        body += rf"\\\emph{{Contribution: {escape_latex(entry['contribution'])}}}"

    return rf"  \cvlistitem{{{body}}}"


def build_latex(
    pub_dir: Path,
    include_contribution: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> str:
    sections: list[str] = [
        "% Auto-generated from publication YAML files",
        "% Requires \\usepackage[hidelinks]{hyperref}",
    ]

    sections.append(r"\section{Publications}")

    sections.append(
        rf"\textit{{{CONTRIBUTION_SYMBOLS['trainee']} denotes trainee\\{CONTRIBUTION_SYMBOLS['equal']} denotes equal contribution}}"
    )

    for filename in PUBLICATION_FILES:
        category = filename.removesuffix(".yaml")
        entries = load_category_entries(
            pub_dir, filename, start_date=start_date, end_date=end_date
        )
        if not entries:
            continue

        rows = [
            (
                to_bound(e["date"], is_end=False) if e.get("date") else "",
                entry_to_latex_item(e, include_contribution=include_contribution),
            )
            for e in entries
        ]
        heading = CATEGORY_HEADINGS.get(
            category, escape_latex(category.replace("_", " ").title())
        )
        sections.extend(["", rf"\subsection*{{{heading}}}"])
        sections.extend(
            render_items_with_divider(
                rows,
                divide_date=divide_date,
                divide_text=divide_text,
            )
        )

    return "\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate LaTeX publications list from YAML files."
    )
    parser.add_argument(
        "--pub-dir", type=Path, default=Path("../../academic-data/publications")
    )
    parser.add_argument("--output", type=Path, default=Path("publications.tex"))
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
        help="Date to use as the cutoff for dividing the publication list.",
    )
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    parser.add_argument(
        "--include-contribution",
        action="store_true",
        help="Include entry contribution notes in the generated LaTeX.",
    )
    args = parser.parse_args()

    tex_content = build_latex(
        args.pub_dir,
        include_contribution=args.include_contribution,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote LaTeX publications to {args.output}")


if __name__ == "__main__":
    main()
