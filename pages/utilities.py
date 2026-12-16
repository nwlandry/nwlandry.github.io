import calendar
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml
from IPython.display import HTML, Markdown, display

PUB_FILE_CATEGORIES: dict[str, str] = {
    "articles.yaml": "articles",
    "preprints.yaml": "preprints",
    "chapters.yaml": "chapters",
    "conference_proceedings.yaml": "conference_proceedings",
    "other.yaml": "other",
    "theses.yaml": "theses",
    "these.yaml": "theses",
}


def readable_list(items: list[Any]) -> str:
    if len(items) < 3:
        return " and ".join(map(str, items))
    *head, tail = items
    return f"{', '.join(map(str, head))}, and {tail}"


def button(url: str, label: str, icon: str) -> str:
    icon_base = icon[:2]
    return f"""<a class="btn btn-outline-dark btn-sm" href="{url}" target="_blank" rel="noopener noreferrer">
        <i class="{icon_base} {icon}" role="img" aria-label="{label}"></i>
        {label}
    </a>"""


def _iter_yaml_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if isinstance(data, dict):
        return [v for v in data.values() if isinstance(v, dict)]
    if isinstance(data, list):
        return [v for v in data if isinstance(v, dict)]
    return []


def _extract_year(entry: dict[str, Any]) -> str:
    raw_val = entry.get("year") if entry.get("year") is not None else entry.get("date")
    if raw_val is None:
        return "Unknown"
    if isinstance(raw_val, (date, datetime)):
        return str(raw_val.year)
    if isinstance(raw_val, int):
        return str(raw_val)
    s = str(raw_val).strip()
    if len(s) >= 4 and s[:4].isdigit():
        return s[:4]
    return s or "Unknown"


def _date_sort_key(entry: dict[str, Any]) -> str:
    """Return a comparable YYYY-MM-DD key for reverse-chronological sorting."""
    raw_val = entry.get("date") if entry.get("date") is not None else entry.get("year")
    if raw_val is None:
        return "0000-00-00"
    if isinstance(raw_val, datetime):
        return raw_val.strftime("%Y-%m-%d")
    if isinstance(raw_val, date):
        return raw_val.strftime("%Y-%m-%d")
    if isinstance(raw_val, int):
        return f"{raw_val:04d}-12-31"

    s = str(raw_val).strip()
    parts = s.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return f"{int(parts[0]):04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"
    if len(parts) == 2 and all(p.isdigit() for p in parts):
        y, m = int(parts[0]), int(parts[1])
        last_day = calendar.monthrange(y, m)[1] if 1 <= m <= 12 else 31
        return f"{y:04d}-{m:02d}-{last_day:02d}"
    if len(parts) == 1 and parts[0].isdigit():
        return f"{int(parts[0]):04d}-12-31"
    return "0000-00-00"


def _format_authors(raw_authors: Any) -> str:
    if not raw_authors:
        return "<strong>Nicholas W. Landry</strong>"
    if isinstance(raw_authors, str):
        raw_authors = [raw_authors]

    names: list[str] = []
    for item in raw_authors:
        if isinstance(item, dict):
            name = str(item.get("name", "")).strip()
        else:
            name = str(item).strip()
        if not name:
            continue
        names.append(
            f"<strong>{name}</strong>" if name == "Nicholas W. Landry" else name
        )

    return readable_list(names) if names else "<strong>Nicholas W. Landry</strong>"


def _format_entry_html(entry: dict[str, Any], category: str) -> str:
    title_str = str(entry.get("title", "")).strip()
    author_str = _format_authors(entry.get("authors"))
    year_str = _extract_year(entry)

    venue = str(
        entry.get("venue") or entry.get("journal") or entry.get("booktitle") or ""
    ).strip()
    status_id = str(entry.get("id") or "").strip()
    publisher = str(entry.get("publisher") or "").strip()
    thesis_type = str(entry.get("thesis") or entry.get("degree") or "").strip()
    isbn = str(entry.get("isbn") or "").strip()

    pub_str = f'{author_str}, "{title_str}",'

    if category == "preprints":
        if venue:
            pub_str += f" <em>{venue}</em>"
        if status_id:
            pub_str += f" <em>{status_id}</em>"
    elif category == "theses":
        if thesis_type:
            pub_str += f", <em>{thesis_type} Thesis</em>"
        else:
            pub_str += ", <em>Thesis</em>"
        if venue:
            pub_str += f", {venue}"
    else:
        if venue:
            pub_str += f" <em>{venue}</em>"
        elif publisher:
            pub_str += f" <em>{publisher}</em>"
        if category == "chapters" and isbn:
            pub_str += f" (ISBN: {isbn})"

    pub_str += f" ({year_str})."

    buttons: list[str] = []
    if entry.get("pdf"):
        buttons.append(button(entry["pdf"], "PDF", "bi-file-earmark-pdf"))
    if entry.get("preprint"):
        buttons.append(button(entry["preprint"], "Preprint", "ai-arxiv"))
    if entry.get("code"):
        buttons.append(button(entry["code"], "Code", "bi-github"))

    pub_url = entry.get("published_url") or entry.get("url")
    if pub_url and category != "preprints":
        buttons.append(button(pub_url, "Published", "ai-archive"))

    button_html = f"<br>{' '.join(buttons)}" if buttons else ""
    return f"<li class='list-group-item border-0'>{pub_str}{button_html}</li>"


def _sort_entries_reverse_chrono(
    entries_with_html: list[tuple[str, int, str]],
) -> list[str]:
    ordered = sorted(
        entries_with_html,
        key=lambda item: (item[0], -item[1]),
        reverse=True,
    )
    return [html for _, _, html in ordered]


def load_publication_data(
    source: str | Path,
    file_categories: dict[str, str] | None = None,
) -> dict[str, list[str]]:
    """Load publications sorted in reverse chronological order per category."""
    categories = file_categories or PUB_FILE_CATEGORIES
    raw_by_cat: dict[str, list[tuple[str, int, str]]] = {
        cat: [] for cat in set(categories.values())
    }
    seq = 0

    src_path = Path(source)
    if src_path.is_dir():
        for filename, category in categories.items():
            for entry in _iter_yaml_records(src_path / filename):
                seq += 1
                raw_by_cat.setdefault(category, []).append(
                    (
                        _date_sort_key(entry),
                        seq,
                        _format_entry_html(entry, category=category),
                    )
                )
    else:
        for entry in _iter_yaml_records(src_path):
            seq += 1
            venue = entry.get("venue") or entry.get("journal")
            thesis_type = entry.get("thesis")
            if entry.get("type"):
                category = str(entry["type"]).strip()
            elif venue is None:
                category = "preprints"
            elif thesis_type:
                category = "theses"
            else:
                category = "articles"

            raw_by_cat.setdefault(category, []).append(
                (
                    _date_sort_key(entry),
                    seq,
                    _format_entry_html(entry, category=category),
                )
            )

    return {
        cat: _sort_entries_reverse_chrono(items) for cat, items in raw_by_cat.items()
    }


def render_entries(items: list[str]) -> None:
    if items:
        display(
            HTML(
                "<ul class='list-group list-group-flush'>" + "\n".join(items) + "</ul>"
            )
        )


def load_software_data(path: str | Path) -> None:
    for _, data in _iter_yaml_records_with_keys(Path(path)):
        display(Markdown("## `" + str(data["title"]) + "`"))
        if data.get("description"):
            display(Markdown(str(data["description"])))
        if data.get("role"):
            display(Markdown("(*" + str(data["role"]) + "*)"))
        buttons: list[str] = []
        if data.get("website"):
            buttons.append(button(data["website"], "Website", "bi-info-circle"))
        if data.get("github"):
            buttons.append(button(data["github"], "Github", "bi-github"))
        if data.get("package"):
            buttons.append(button(data["package"], "Package", "bi-box-seam"))
        if buttons:
            display(HTML(" ".join(buttons)))


def _iter_yaml_records_with_keys(path: Path) -> list[tuple[Any, dict[str, Any]]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if isinstance(data, dict):
        return [(k, v) for k, v in data.items() if isinstance(v, dict)]
    if isinstance(data, list):
        return [(i, v) for i, v in enumerate(data) if isinstance(v, dict)]
    return []
