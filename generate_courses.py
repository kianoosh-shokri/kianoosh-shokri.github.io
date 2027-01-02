#!/usr/bin/env python3
"""Build courses.html and copy its linked lectures and evaluation PDFs into the published website.

Put all Calculus I lectures in courses/calculus-1/shared/. Other courses use
courses/<course>/<term>/. Name the files lecture-01.html,
lecture-02.html, ... or lecture-01-02.html for a combined lecture file.
For identical lecture numbers an HTML page takes priority over a PDF.
Keep each evaluation.pdf in its own term folder, even for Calculus I.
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
LECTURE_FILE = re.compile(r"lecture-(\d+)(?:-(\d+))?\.(?:html|pdf)", re.IGNORECASE)

# The order here is the order on the page. The folder and term IDs also
# provide the permanent anchors used by the CV links.
COURSES = (
    {
        "id": "calculus-1",
        "title": "Calculus I",
        "institution": "University of Ottawa",
        "code": "MAT 1320",
        "shared": True,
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
    """Collect existing HTML lectures, PDF lectures and evaluations."""
    folder = root / "courses" / course_id / term_id
    lecture_files = {}
    evaluation = None
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".html", ".pdf"}:
                continue
            if path.name.lower() == "evaluation.pdf":
                if evaluation is not None:
                    raise ValueError(f"Two evaluation PDFs in {folder}; keep just evaluation.pdf.")
                evaluation = path
                continue
            match = LECTURE_FILE.fullmatch(path.name)
            if not match:
                raise ValueError(
                    f"Unrecognized course file: {path.relative_to(root)}. "
                    "Use lecture-01.html, lecture-01-02.html, their PDF equivalents, or evaluation.pdf."
                )
            first = int(match.group(1))
            last = int(match.group(2) or match.group(1))
            if first < 1 or last < first:
                raise ValueError(f"Invalid lecture numbers in {path.relative_to(root)}.")
            key = (first, last, path.suffix.lower())
            if key in lecture_files:
                raise ValueError(f"Duplicate lectures: {lecture_files[key].name} and {path.name} in {folder}.")
            lecture_files[key] = path
    lectures = [
        (first, last, path)
        for (first, last, ext), path in lecture_files.items()
        if ext == ".html" or (first, last, ".html") not in lecture_files
    ]
    check_ranges(lectures, folder.relative_to(root))
    if evaluation is None and fallback and (root / fallback).is_file():
        evaluation = root / fallback
    return lectures, evaluation


def check_ranges(lectures, location):
    lectures.sort(key=lambda item: (item[0], item[1]))
    for previous, current in zip(lectures, lectures[1:]):
        if current[0] <= previous[1]:
            raise ValueError(
                f"Overlapping lecture numbers: {previous[2].name} and {current[2].name} "
                f"in {location}. Keep distinct lecture numbers or matching ranges."
            )

def course_sections(root, course):
    """Resolve each displayed lecture list, plus any term-specific evaluations."""
    code = course["id"]
    terms = [(term, name, *read_term(root, code, term, fallback))
             for term, name, fallback in course["terms"]]
    if not course.get("shared"):
        for term, name, lectures, report in terms:
            yield term, [(term, name)], lectures, ([(name, report)] if report else []), {}
        return

    common, misplaced = read_term(root, code, "shared", None)
    if misplaced:
        raise ValueError("Put evaluation.pdf inside its own term folder, outside shared/.")
    # A shared file is authoritative. Preserve lectures uploaded under the old
    # folder layout until the instructor moves them to shared/.
    chosen = {(first, last): path for first, last, path in common}
    candidates = {}
    for term, name, lectures, report in terms:
        for first, last, path in lectures:
            candidates.setdefault((first, last), []).append(path)
    for key, paths in candidates.items():
        if key in chosen:
            continue
        pages = [p for p in paths if p.suffix.lower() == ".html"] or paths
        if any(p.read_bytes() != pages[0].read_bytes() for p in pages[1:]):
            names = ", ".join(str(p.relative_to(root)) for p in pages)
            raise ValueError(f"Different copies of a lecture in {names}. "
                             f"Put the preferred copy in courses/{code}/shared/.")
        chosen[key] = pages[0]
    lectures = [(a, b, source) for (a, b), source in chosen.items()]
    check_ranges(lectures, f"courses/{code}/shared and existing term folders")
    terms_only = [(term, name) for term, name, _, _ in terms]
    evaluations = [(name, report) for _, name, _, report in terms if report]
    # Keep old direct HTML bookmarks functional without duplicating the lecture.
    redirects = {}
    for first, last, page in lectures:
        if page.suffix.lower() == ".html":
            for term, _ in terms_only:
                alias = root / "courses" / code / term / page.name
                if alias != page:
                    redirects[alias] = page
            for old in candidates.get((first, last), []):
                if old.suffix.lower() == ".html" and old != page:
                    redirects[old] = page
    yield "shared", terms_only, lectures, evaluations, redirects


def material_href(path, root):
    return escape(quote(path.relative_to(root).as_posix(), safe="/"), quote=True)


def render_materials(root):
    """Return HTML plus the set of source files it actually links to."""
    lines = []
    assets = set()
    redirects = {}
    for course in COURSES:
        course_id = course["id"]
        title = escape(course["title"])
        meta = escape(f'{course["institution"]} · {course["code"]}')
        lines.extend((
            f'      <details class="course" id="{course_id}">',
            f'        <summary><h2>{title}<span class="course-meta">{meta}</span></h2></summary>',
            '        <div class="course-content">',
        ))
        for term_id, terms, lectures, evaluations, aliases in course_sections(root, course):
            redirects.update(aliases)
            anchor = f"{course_id}-{term_id}"
            shared = term_id == "shared"
            term_title = ", ".join(name for _, name in terms)
            if shared:
                # All old and new CV links open this same group.
                heading = " · ".join(
                    f'<span id="{course_id}-{term}" style="white-space:nowrap;scroll-margin-top:1.5rem">{escape(name)}</span>'
                    for term, name in terms
                )
            else:
                heading = escape(term_title)
            lines.extend((
                f'          <section class="term" id="{anchor}" aria-labelledby="{anchor}-heading">',
                f'            <h3 id="{anchor}-heading">{heading}</h3>',
            ))
            if lectures:
                lines.extend(('            <h4>Lecture notes</h4>', '            <ul class="lectures">'))
                for first, last, path in lectures:
                    label = f"Lecture {first}" if first == last else f"Lectures {first}–{last}"
                    file_type = path.suffix[1:].upper()
                    accessible = escape(f'{label}, {course["title"]}, {term_title} ({file_type})', quote=True)
                    lines.append(
                        f'              <li><a href="{material_href(path, root)}" aria-label="{accessible}">'
                        f'<span class="lecture-label">{label}</span><span class="file-type">{file_type}</span></a></li>'
                    )
                    assets.add(path)
                lines.append('            </ul>')
            if shared and evaluations:
                lines.append('            <h4>Teaching evaluations</h4>')
            for name, evaluation in evaluations:
                label = escape(f'Teaching evaluation for {course["title"]}, {name} (PDF)', quote=True)
                link_text = escape(name) if shared else "Teaching evaluation"
                lines.append(
                    f'            <p class="evaluation"><a href="{material_href(evaluation, root)}" '
                    f'aria-label="{label}">{link_text} <span class="file-type">(PDF)</span></a></p>'
                )
                assets.add(evaluation)
            if not lectures and not evaluations:
                lines.append('            <p class="availability">No materials are currently available for this term.</p>')
            lines.append('          </section>')
        lines.extend(('        </div>', '      </details>'))
    return "\n".join(lines), assets, redirects


def build(output: Path) -> None:
    output = Path(output).resolve()
    if output == ROOT or output in ROOT.parents or output.is_relative_to(ROOT / "courses"):
        raise ValueError("Choose a separate output directory, such as public, outside the source course folders.")
    template = (ROOT / "courses.html").read_text(encoding="utf-8")
    if template.count(START) != 1 or template.count(END) != 1 or template.index(START) >= template.index(END):
        raise ValueError("Keep exactly one correctly ordered pair of COURSE MATERIALS comments in courses.html.")
    materials, assets, redirects = render_materials(ROOT)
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
        if source.suffix.lower() == ".html" and source.is_relative_to(ROOT / "courses/calculus-1"):
            text = source.read_text(encoding="utf-8")
            text = re.sub(r"\bMAT 1320X\b", "MAT 1320", text)
            destination.write_text(text, encoding="utf-8")
        else:
            shutil.copy2(source, destination)
    for alias, target in redirects.items():
        destination = output / alias.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        link = "../" + escape(quote(target.relative_to(alias.parent.parent).as_posix(), safe="/"))
        destination.write_text(
            '<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0;url={link}"><title>Calculus I</title>'
            f'</head><body><a href="{link}">Open the Calculus I lecture</a></body></html>',
            encoding="utf-8",
        )
    (output / "courses.html").write_text(rendered, encoding="utf-8")
    # Winter 2027 is an optional extra page. Leave the shared lecture files in place.
    if (ROOT / "mat1320-winter-2027.html").is_file():
        from winter2027 import publish_course
        publish_course(ROOT, output)
    print(f"Course materials ready: {len(assets)} linked in {output / 'courses.html'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "public")
    build(parser.parse_args().output)
