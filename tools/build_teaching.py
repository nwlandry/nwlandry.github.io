from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from utilities import escape_latex, overlaps_range, to_bound, date_bounds, format_span, human_date

import yaml


def load_yaml_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def render_items_with_divider(
    items: list[tuple[str, str]],
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    """items is a list of (sort_date_yyyy_mm_dd, latex_cvlistitem_str) sorted descending."""
    cutoff = to_bound(divide_date, is_end=False) if divide_date else None
    label = divide_text if divide_text is not None else f"Prior to {escape_latex(divide_date)}"
    divider_tex = rf"\noindent\hrulefill {label}\hrulefill\par"

    lines: list[str] = []
    divider_inserted = False
    in_list = False

    for entry_dt, item_tex in items:
        if cutoff and not divider_inserted and entry_dt and entry_dt != "0000-01-01" and entry_dt < cutoff:
            if in_list:
                lines.append(r"\end{itemize}")
                in_list = False
            lines.append(divider_tex)
            divider_inserted = True

        if not in_list:
            lines.append(r"\begin{itemize}")
            in_list = True

        lines.append(item_tex + "\n")

    if in_list:
        lines.append(r"\end{itemize}")

    return lines


def build_courses_section(
    teaching_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    blocks = load_yaml_list(teaching_dir / "courses.yaml")
    if not blocks:
        return []

    rows: list[tuple[str, str]] = []
    for block in blocks:
        role = escape_latex(block.get("role", ""))
        inst = escape_latex(block.get("institution", ""))
        loc = escape_latex(block.get("location", ""))
        block_lo, block_hi = date_bounds(block.get("start_date"), block.get("end_date"))
        span = format_span(block.get("start_date"), block.get("end_date"), open_end="Present")

        header_parts = [p for p in (role, inst, loc, span) if p]
        header = ", ".join(header_parts)

        courses = block.get("courses") or []
        course_lines: list[str] = []
        for c in courses:
            if not isinstance(c, dict):
                continue
            terms = c.get("terms") or []
            if start_date or end_date:
                matching_terms = []
                for t in terms:
                    t_lo, t_hi = date_bounds(None, None, t)
                    if overlaps_range(t_lo, t_hi, start_date, end_date):
                        matching_terms.append(t)
                if not matching_terms and not overlaps_range(block_lo, block_hi, start_date, end_date):
                    continue
                display_terms = matching_terms if matching_terms else terms
            else:
                display_terms = terms

            code = escape_latex(c.get("code", ""))
            title = escape_latex(c.get("title", ""))
            terms_str = escape_latex(", ".join(str(t) for t in display_terms if t))
            label = f"{code}: {title}" if (code and title) else (title or code)
            if terms_str:
                label += f" ({terms_str})"
            if label:
                course_lines.append(label)

        if not course_lines and not overlaps_range(block_lo, block_hi, start_date, end_date):
            continue

        body = header
        if course_lines:
            body += r"\\" + r"\textit{" + r"\\".join(course_lines) + "}"
        rows.append((block_lo, rf"  \cvlistitem{{{body}}}"))

    if not rows:
        return []

    rows.sort(key=lambda r: r[0], reverse=True)
    out = ["", r"\subsection{Courses Taught}"]
    out.extend(render_items_with_divider(rows, divide_date=divide_date, divide_text=divide_text))
    return out


def build_guest_lectures_section(
    teaching_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
) -> list[str]:
    entries = load_yaml_list(teaching_dir / "guest_lectures.yaml")
    if not entries:
        return []

    rows: list[tuple[str, str]] = []
    for item in entries:
        course_title = escape_latex(item.get("title", ""))
        code = escape_latex(item.get("code", ""))
        inst = escape_latex(item.get("institution", ""))
        course_label = f"{code}: {course_title}" if (code and course_title) else (course_title or code)

        activities = item.get("activities") or []
        matched_acts: list[tuple[str, str]] = []
        for act in activities:
            if not isinstance(act, dict):
                continue
            lo, hi = date_bounds(None, None, act.get("date"))
            if not overlaps_range(lo, hi, start_date, end_date):
                continue
            lec = escape_latex(act.get("lecture", ""))
            dt_str = escape_latex(human_date(format_date_val(act.get("date"))))
            desc = f"``{lec}''" if lec else ""
            if dt_str:
                desc = f"{desc} ({dt_str})" if desc else dt_str
            if desc:
                matched_acts.append((lo, desc))

        if not matched_acts:
            continue

        matched_acts.sort(key=lambda t: t[0], reverse=True)
        latest_lo = matched_acts[0][0]
        parts = [p for p in (course_label, inst) if p]
        body = ", ".join(parts) + r"\\" + r"\textit{" + r"\\".join(t[1] for t in matched_acts) + "}"
        rows.append((latest_lo, rf"  \cvlistitem{{{body}}}"))

    if not rows:
        return []

    rows.sort(key=lambda r: r[0], reverse=True)
    out = ["", r"\subsection{Guest Lectures}"]
    out.extend(render_items_with_divider(rows, divide_date=divide_date, divide_text=divide_text))
    return out


def build_prof_dev_section(
    teaching_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    include_requirements: bool = False,
) -> list[str]:
    programs = load_yaml_list(teaching_dir / "professional_development.yaml")
    if not programs:
        return []

    rows: list[tuple[str, str]] = []
    for prog in programs:
        prog_name = escape_latex(prog.get("program", ""))
        inst = escape_latex(prog.get("institution", ""))
        loc = escape_latex(prog.get("location", ""))
        header = ", ".join(p for p in (prog_name, inst, loc) if p)

        activities = prog.get("activities") or []
        matched_acts: list[tuple[str, str]] = []
        for act in activities:
            if not isinstance(act, dict):
                continue
            lo, hi = date_bounds(act.get("start_date"), act.get("end_date"))
            if not overlaps_range(lo, hi, start_date, end_date):
                continue
            title = escape_latex(act.get("title", ""))
            span = format_span(act.get("start_date"), act.get("end_date"), open_end="")
            act_line = f"{title} ({span})" if (title and span) else (title or span)
            if include_requirements and isinstance(act.get("requirements"), list):
                reqs = "; ".join(escape_latex(r) for r in act["requirements"] if r)
                if reqs:
                    act_line += f" -- {reqs}"
            if act_line:
                matched_acts.append((hi if hi != "9999-12-31" else lo, act_line))

        if not matched_acts:
            continue

        matched_acts.sort(key=lambda t: t[0], reverse=True)
        latest_dt = matched_acts[0][0]
        body = header
        if matched_acts:
            body += r"\\" + r"\textit{" + r"\\".join(t[1] for t in matched_acts) + "}"
        rows.append((latest_dt, rf"  \cvlistitem{{{body}}}"))

    if not rows:
        return []

    rows.sort(key=lambda r: r[0], reverse=True)
    out = ["", r"\subsection{Teaching Professional Development}"]
    out.extend(render_items_with_divider(rows, divide_date=divide_date, divide_text=divide_text))
    return out


def build_latex(
    teaching_dir: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    divide_date: str | None = None,
    divide_text: str | None = None,
    include_requirements: bool = False,
) -> str:
    lines: list[str] = [
        "% Auto-generated from teaching YAML files",
        r"\section{Teaching}",
    ]

    lines.extend(
        build_courses_section(
            teaching_dir,
            start_date=start_date,
            end_date=end_date,
            divide_date=divide_date,
            divide_text=divide_text,
        )
    )
    lines.extend(
        build_guest_lectures_section(
            teaching_dir,
            start_date=start_date,
            end_date=end_date,
            divide_date=divide_date,
            divide_text=divide_text,
        )
    )
    lines.extend(
        build_prof_dev_section(
            teaching_dir,
            start_date=start_date,
            end_date=end_date,
            divide_date=divide_date,
            divide_text=divide_text,
            include_requirements=include_requirements,
        )
    )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LaTeX teaching section from YAML files.")
    parser.add_argument(
        "--teaching-dir",
        type=Path,
        default=Path("../academic-data/teaching"),
        help="Directory containing teaching YAML files.",
    )
    parser.add_argument("--output", type=Path, default=Path("teaching.tex"))
    parser.add_argument("--start-date", default=None, help="Inclusive start date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    parser.add_argument("--end-date", default=None, help="Inclusive end date (YYYY, YYYY-MM, or YYYY-MM-DD).")
    parser.add_argument("--divide-date", default=None, help="Date to use as the cutoff for dividing teaching entries.")
    parser.add_argument(
        "--divide-text",
        default=None,
        help="Text to display for the divider (default: 'Prior to {divide_date}').",
    )
    parser.add_argument(
        "--include-requirements",
        action="store_true",
        help="Include program requirements in professional development entries.",
    )
    args = parser.parse_args()

    tex_content = build_latex(
        args.teaching_dir,
        start_date=args.start_date,
        end_date=args.end_date,
        divide_date=args.divide_date,
        divide_text=args.divide_text,
        include_requirements=args.include_requirements,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(tex_content, encoding="utf-8")
    print(f"Wrote teaching LaTeX to {args.output}")


if __name__ == "__main__":
    main()