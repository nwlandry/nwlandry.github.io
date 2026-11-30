from __future__ import annotations

import argparse
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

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


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if isinstance(data, dict) else {}


def format_date(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value).strip()


def extract_year(date_str: str) -> str:
    match = re.match(r"^(\d{4})", date_str.strip())
    return match.group(1) if match else date_str


def in_date_range(date_str: str, start_date: str | None = None, end_date: str | None = None) -> bool:
    if not start_date and not end_date:
        return True
    if not date_str:
        return False

    lo = f"{start_date}-01-01"[:10] if start_date else "0000-01-01"
    hi = f"{end_date}-12-31"[:10] if end_date else "9999-12-31"
    entry_lo = f"{date_str}-01-01"[:10]
    entry_hi = f"{date_str}-12-31"[:10]
    return entry_hi >= lo and entry_lo <= hi


def load_category_entries(
    pub_dir: Path,
    filename: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    raw_data = load_yaml(pub_dir / filename)
    entries: list[dict[str, Any]] = []
    for raw in raw_data.values():
        if not isinstance(raw, dict):
            continue
        entry = dict(raw)
        entry["date"] = format_date(entry.get("date"))
        if not in_date_range(entry["date"], start_date, end_date):
            continue
        entries.append(entry)

    entries.sort(key=lambda e: e.get("date", ""), reverse=True)
    return entries


def format_authors_latex(authors: list[Any], highlight_name: str = "Nicholas W. Landry") -> str:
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

    if len(formatted) == 0:
        return ""
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]} and {formatted[1]}"
    return f"{', '.join(formatted[:-1])}, and {formatted[-1]}"


def entry_to_latex_item(entry: dict[str, Any], include_contribution: bool = False) -> str:
    authors_tex = format_authors_latex(entry.get("authors", []))
    title_tex = escape_latex(entry.get("title", ""))
    year_tex = escape_latex(extract_year(entry.get("date", "")))

    details: list[str] = []
    if entry.get("venue"):
        details.append(rf"\textit{{{escape_latex(entry['venue'])}}}")
    else:
        details.append(r"Preprint")
    details.append(f" ({year_tex}).")
    if entry.get("thesis"):
        details.append(f"{escape_latex(entry['thesis'])} thesis")
    if entry.get("doi"):
        doi_str = str(entry["doi"])
        details.append(rf"\\DOI: \href{{https://doi.org/{doi_str}}}{{{escape_latex(doi_str)}}}")
    elif entry.get("published_url"):
        url_str = str(entry["published_url"])
        details.append(rf"\\\href{{{url_str}}}{{link}}")
    if entry.get("id"):
        id_str = str(entry["id"])
        if entry.get("preprint"):
            details.append(rf"\\\href{{{entry['preprint']}}}{{{escape_latex(id_str)}}}")
        else:
            details.append(escape_latex(id_str))

    body = f"{authors_tex}, ``{title_tex}'',"
    if details:
        body += f" {' '.join(details)}"
    if include_contribution and entry.get("contribution"):
        body += r"\\\emph{Contribution: " + f"{escape_latex(entry['contribution'])}" + "}"

    return r"  \cvlistitem{" + body + r"}"


def build_latex(
    pub_dir: Path,
    include_contribution: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    sections: list[str] = [
        "% Auto-generated from publication YAML files",
        "% Requires \\usepackage[hidelinks]{hyperref}",
    ]

    for filename in PUBLICATION_FILES:
        category = filename.removesuffix(".yaml")
        entries = load_category_entries(
            pub_dir,
            filename,
            start_date=start_date,
            end_date=end_date,
        )
        if not entries:
            continue

        heading = CATEGORY_HEADINGS.get(category, escape_latex(category.replace("_", " ").title()))
        sections.append("")
        # sections.append(rf"\section*{{{heading}}}")
        sections.append(r"\begin{itemize}")
        for entry in entries:
            sections.append(entry_to_latex_item(entry, include_contribution=include_contribution) + "\n")
        sections.append(r"\end{itemize}")

    return "\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LaTeX publications list from YAML files.")
    parser.add_argument("--pub-dir", type=Path, default=Path("../academic-data/publications"))
    parser.add_argument("--output", type=Path, default=Path("publications.tex"))
    parser.add_argument("--start-date", default=None, help="Inclusive start date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    parser.add_argument("--end-date", default=None, help="Inclusive end date (YYYY, YYYY-MM, or YYYY-MM-DD).")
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
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote LaTeX publications to {args.output}")


if __name__ == "__main__":
    main()