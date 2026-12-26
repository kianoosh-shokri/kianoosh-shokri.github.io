#!/usr/bin/env python3
"""Build courses.html and copy its PDFs into the published website.

Put PDFs in courses/<course>/<term>/, named lecture-01.pdf,
lecture-02.pdf, ... or lecture-01-02.pdf for a combined lecture file.
Name the optional teaching evaluation evaluation.pdf.
No dependencies beyond Python's standard library are required.
"""
from html import escape
from pathlib import Path
from urllib.parse import quote
import argparse
import re
import shutil

ROOT = Path(__file__).resolve().parent
START = "<!-- COURSE MATERIALS START -->"
END = "<!-- COURSE MATERIALS END -->"
LECTURE_FILE = re.compile(r"lecture-(\d+)(?:-(\d+))?\.pdf", re.IGNORECASE)

# The order here is the order on the page. The folder and term IDs also
# provide the permanent anchors used by the CV links.
COURSES = (
    {
        "id": "calculus-1",
        "title": "Calculus I",
        "institution": "University of Ottawa",
        "code": "MAT 1320",
        "terms": (
            ("winter-2027", "Winter 2027", None),
            ("summer-2026", "Summer 2026", None),
            ("fall-2025", "Fall 2025", "Calculus_I_Fall_2025_Evaluation.pdf"),
        ),
    },
    {
        "id": "linear-algebra",
        "title": "Introduction to Linear Algebra",
        "institution": "University of Ottawa",
        "code": "MAT 1341",
        "terms": (("fall-2026", "Fall 2026", None),),
    },
    {
        "id": "automata",
        "title": "Theory of Automata",
        "institution": "Carleton University",
        "code": "MATH 4805/5605 · COMP 4805",
        "terms": (("fall-2026", "Fall 2026", None),),
    },
    {
        "id": "calculus-2",
        "title": "Calculus II",
        "institution": "University of Ottawa",
        "code": "MAT 1322",
        "terms": (("winter-2025", "Winter 2025", "Calculus_II_Winter_2025_Evaluation.pdf"),),
    },
)


def read_term(root, course_id, term_id, fallback):
    """Find only uploaded PDFs; do not create links to missing files."""
    folder = root / "courses" / course_id / term_id
    lectures = []
    evaluation = None
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix.lower() != ".pdf":
                continue
            if path.name.lower() == "evaluation.pdf":
                if evaluation is not None:
                    raise ValueError(f"Two evaluation PDFs in {folder}; keep just evaluation.pdf.")
                evaluation = path
                continue
            match = LECTURE_FILE.fullmatch(path.name)
            if not match:
                raise ValueError(
                    f"Unrecognized PDF name: {path.relative_to(root)}. "
                    "Use lecture-01.pdf, lecture-01-02.pdf, or evaluation.pdf."
                )
            first = int(match.group(1))
            last = int(match.group(2) or match.group(1))
            if first < 1 or last < first:
                raise ValueError(f"Invalid lecture numbers in {path.relative_to(root)}.")
            lectures.append((first, last, path))
    lectures.sort(key=lambda item: (item[0], item[1]))
    for previous, current in zip(lectures, lectures[1:]):
        if current[0] <= previous[1]:
            raise ValueError(
                f"Overlapping lecture numbers: {previous[2].name} and {current[2].name} "
                f"in {folder.relative_to(root)}. Keep one PDF for each lecture or range."
            )
    if evaluation is None and fallback and (root / fallback).is_file():
        evaluation = root / fallback
    return lectures, evaluation


def pdf_href(path, root):
    return escape(quote(path.relative_to(root).as_posix(), safe="/"), quote=True)


def render_materials(root):
    """Return HTML plus the set of source PDFs it actually links to."""
    lines = []
    assets = set()
    for course in COURSES:
        course_id = course["id"]
        title = escape(course["title"])
        meta = escape(f'{course["institution"]} · {course["code"]}')
        lines.extend((
            f'      <details class="course" id="{course_id}">',
            f'        <summary><h2>{title}<span class="course-meta">{meta}</span></h2></summary>',
            '        <div class="course-content">',
        ))
        for term_id, term_title, fallback in course["terms"]:
            anchor = f"{course_id}-{term_id}"
            lectures, evaluation = read_term(root, course_id, term_id, fallback)
            lines.extend((
                f'          <section class="term" id="{anchor}" aria-labelledby="{anchor}-heading">',
                f'            <h3 id="{anchor}-heading">{escape(term_title)}</h3>',
            ))
            if evaluation:
                label = escape(f'Teaching evaluation for {course["title"]}, {term_title} (PDF)', quote=True)
                lines.append(
                    f'            <p class="evaluation"><a href="{pdf_href(evaluation, root)}" '
                    f'aria-label="{label}">Teaching evaluation <span class="file-type">(PDF)</span></a></p>'
                )
                assets.add(evaluation)
            if lectures:
                lines.extend(('            <h4>Lecture notes</h4>', '            <ul class="lectures">'))
                for first, last, path in lectures:
                    label = f"Lecture {first}" if first == last else f"Lectures {first}–{last}"
                    accessible = escape(f'{label}, {course["title"]}, {term_title} (PDF)', quote=True)
                    lines.append(
                        f'              <li><a href="{pdf_href(path, root)}" aria-label="{accessible}">'
                        f'<span class="lecture-label">{label}</span><span class="file-type">PDF</span></a></li>'
                    )
                    assets.add(path)
                lines.append('            </ul>')
            if not lectures and evaluation is None:
                lines.append('            <p class="availability">No materials are currently available for this term.</p>')
            lines.append('          </section>')
        lines.extend(('        </div>', '      </details>'))
    return "\n".join(lines), assets


def build(output: Path) -> None:
    output = Path(output).resolve()
    if output == ROOT or output in ROOT.parents or output.is_relative_to(ROOT / "courses"):
        raise ValueError("Choose a separate output directory, such as public, outside the source course folders.")
    template = (ROOT / "courses.html").read_text(encoding="utf-8")
    if template.count(START) != 1 or template.count(END) != 1 or template.index(START) >= template.index(END):
        raise ValueError("Keep exactly one correctly ordered pair of COURSE MATERIALS comments in courses.html.")
    materials, assets = render_materials(ROOT)
    rendered = template.split(START, 1)[0] + START + "\n" + materials + "\n" + END + template.split(END, 1)[1]
    output.mkdir(parents=True, exist_ok=True)
    # Only the generated course directory is replaced; the rest of the site
    # remains under the existing CV, research, and teaching builders.
    course_output = output / "courses"
    if course_output.exists():
        shutil.rmtree(course_output)
    for source in sorted(assets):
        destination = output / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    (output / "courses.html").write_text(rendered, encoding="utf-8")
    print(f"Course materials ready: {len(assets)} PDFs linked in {output / 'courses.html'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "public")
    build(parser.parse_args().output)
