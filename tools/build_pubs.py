from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml

from utilities import escape_latex, extract_year, format_date, in_date_range, to_bound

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
    "preprints": "Preprints \\& Working Papers",
    "theses": "Theses",
}


def load_category_entries(
    pub_dir: Path,
    filename: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    path = pub_dir / filename
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as f:
        raw_data = yaml.safe_load(f) or []
    entries: list[dict[str, Any]] = []
    for raw in raw_data.values():
        if not isinstance(raw, dict):
            continue
        entry = dict(raw)
        entry["date"] = format_date(entry.get("date"))
        if in_date_range(entry["date"], start_date, end_date):
            entries.append(entry)

    entries.sort(key=lambda e: e.get("date", ""), reverse=True)
    return entries


def format_authors_latex(
    authors: list[Any], highlight_name: str = "Nicholas W. Landry"
) -> str:
    contribution_symbols = {"trainee": "*", "equal": r"$\dagger$"}
    formatted: list[str] = []
    for author in authors:
        name = author["name"] if isinstance(author, dict) else str(author)
        escaped = escape_latex(name)
        if name == highlight_name:
            escaped = rf"\textbf{{{escaped}}}"
        if isinstance(author, dict):
            roles = author.get("roles")
            if roles == "trainee" or (isinstance(roles, list) and "trainee" in roles):
                escaped += contribution_symbols["trainee"]
            notes = author.get("notes")
            if notes == "equal" or (isinstance(notes, list) and "equal" in notes):
                escaped += contribution_symbols["equal"]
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


def render_entries_with_divider(
    entries: list[dict[str, Any]],
    include_contribution: bool = False,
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
        entry_dt = to_bound(entry["date"], is_end=False) if entry.get("date") else ""
        if cutoff and not divider_inserted and entry_dt and entry_dt < cutoff:
            if in_list:
                lines.append(r"\end{itemize}")
                in_list = False
            lines.append(divider_tex)
            divider_inserted = True

        if not in_list:
            lines.append(r"\begin{itemize}")
            in_list = True

        lines.append(
            entry_to_latex_item(entry, include_contribution=include_contribution) + "\n"
        )

    if in_list:
        lines.append(r"\end{itemize}")

    return lines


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

    for filename in PUBLICATION_FILES:
        category = filename.removesuffix(".yaml")
        entries = load_category_entries(
            pub_dir, filename, start_date=start_date, end_date=end_date
        )
        if not entries:
            continue

        heading = CATEGORY_HEADINGS.get(
            category, escape_latex(category.replace("_", " ").title())
        )
        sections.extend(["", rf"\subsection*{{{heading}}}"])
        sections.extend(
            render_entries_with_divider(
                entries,
                include_contribution=include_contribution,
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
        "--pub-dir", type=Path, default=Path("../academic-data/publications")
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
