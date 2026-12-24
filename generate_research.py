#!/usr/bin/env python3
"""Build the Research page and its PDF from the same HTML content.

Edit research.html between RESEARCH START and RESEARCH END, then run
``python3 generate_research.py``. The existing generate_cv.py can also call
``build(engine, output)`` after building the homepage and CV.

Requires Python 3, Pandoc, and pdfLaTeX (or Tectonic). No Python packages
are needed. Website-only regions are excluded from the generated statement.
"""

from pathlib import Path
from html.parser import HTMLParser
import argparse
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
WEBSITE = "https://kianoosh-shokri.com"
RESEARCH_MARKER = re.compile(r"<!--\s*RESEARCH\s+(START|END)\s*-->")
WEB_MARKER = re.compile(r"<!--\s*WEB\s+ONLY\s+(START|END)\s*-->")


class _MetadataReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.authors = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "meta":
            return
        attributes = dict(attrs)
        if (attributes.get("name") or "").lower() == "author":
            self.authors.append((attributes.get("content") or "").strip())


def extract_research(source: str) -> str:
    """Extract one marked research region and strip paired web-only regions."""
    markers = list(RESEARCH_MARKER.finditer(source))
    if len(markers) != 2 or [m.group(1) for m in markers] != ["START", "END"]:
        raise ValueError(
            "research.html must contain exactly one RESEARCH START comment "
            "followed by exactly one RESEARCH END comment."
        )
    fragment = source[markers[0].end():markers[1].start()]

    # A small stack allows paired or nested WEB ONLY blocks and does not rely
    # on line breaks, indentation, or the number of spaces in a comment.
    parts = []
    depth = 0
    cursor = 0
    for marker in WEB_MARKER.finditer(fragment):
        if marker.group(1) == "START":
            if depth == 0:
                parts.append(fragment[cursor:marker.start()])
            depth += 1
        else:
            if depth == 0:
                raise ValueError("WEB ONLY END has no matching WEB ONLY START.")
            depth -= 1
            if depth == 0:
                cursor = marker.end()
    if depth:
        raise ValueError("A WEB ONLY START comment is missing its WEB ONLY END.")
    parts.append(fragment[cursor:])
    fragment = "".join(parts).strip()
    if not fragment or not re.search(r"<h2\b", fragment, flags=re.I):
        raise ValueError("The research region must contain content and an h2 heading.")
    return fragment


def _run(command, *, cwd=None, input_text=None):
    try:
        result = subprocess.run(
            command, cwd=cwd, input=input_text, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Required program not found: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        tail = "\n".join((exc.stdout or "").splitlines()[-60:])
        raise RuntimeError(f"{command[0]} failed:\n{tail}") from exc
    return result.stdout


def build(engine: str, output: Path) -> None:
    """Build research output without changing the homepage or CV files."""
    if engine not in ("pdflatex", "tectonic"):
        raise ValueError("Choose the PDF engine 'pdflatex' or 'tectonic'.")
    output = Path(output).resolve()
    assets = ROOT / "assets" / "research-katex"
    if output == ROOT or output in ROOT.parents:
        raise ValueError("Choose a separate output directory, not the source directory or its parent.")
    if (ROOT / "assets").resolve() == output or (ROOT / "assets").resolve() in output.parents:
        raise ValueError("The output directory must not be inside the source assets directory.")
    if output.exists() and not output.is_dir():
        raise ValueError(f"The output path is not a directory: {output}")

    required = [
        ROOT / "research.html", ROOT / "research.css", ROOT / "research.js",
        ROOT / "research-template.tex", assets / "katex.min.js",
        assets / "katex.min.css",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.is_file()]
    if not (assets / "fonts").is_dir() or not any((assets / "fonts").glob("*")):
        missing.append("assets/research-katex/fonts/")
    if missing:
        raise FileNotFoundError("Missing research build files: " + ", ".join(missing))
    for executable in ("pandoc", engine):
        if not shutil.which(executable):
            raise RuntimeError(f"Required program not found: {executable}")

    source = (ROOT / "research.html").read_text(encoding="utf-8")
    metadata = _MetadataReader()
    metadata.feed(source)
    if len(metadata.authors) != 1 or not metadata.authors[0]:
        raise ValueError('research.html must have exactly one nonempty <meta name="author" content="...">.')
    fragment = extract_research(source)

    with tempfile.TemporaryDirectory(prefix="research-statement-") as temporary:
        tmp = Path(temporary)
        tex = tmp / "Research_Statement.tex"
        _run(
            [
                "pandoc", "--from=html+tex_math_single_backslash", "--to=latex",
                "--standalone", "--wrap=none", "--shift-heading-level-by=-1",
                "--template", str(ROOT / "research-template.tex"),
                "--metadata", "title=Research Statement",
                "--metadata", "author=" + metadata.authors[0],
                "--metadata", "website=" + WEBSITE,
                "-o", str(tex),
            ],
            input_text=fragment,
        )
        if engine == "tectonic":
            # Tectonic reruns LaTeX as needed and disables shell execution
            # in untrusted mode.
            log = _run(["tectonic", "--untrusted", "--outdir", str(tmp), str(tex)], cwd=tmp)
        else:
            command = [
                "pdflatex", "-interaction=nonstopmode", "-halt-on-error",
                "-no-shell-escape", "Research_Statement.tex",
            ]
            _run(command, cwd=tmp)
            log = _run(command, cwd=tmp)
        pdf = tmp / "Research_Statement.pdf"
        if not pdf.is_file() or pdf.stat().st_size == 0:
            raise RuntimeError("LaTeX did not create Research_Statement.pdf.")

        # Build successfully before writing into the deployment directory.
        # Leave all unrelated public files, including CV.pdf, intact.
        output.mkdir(parents=True, exist_ok=True)
        for filename in ("research.html", "research.css", "research.js"):
            shutil.copy2(ROOT / filename, output / filename)
        destination_assets = output / "assets" / "research-katex"
        shutil.copytree(assets, destination_assets, dirs_exist_ok=True)
        for generated in (tex, pdf):
            shutil.copy2(generated, output / generated.name)
        for line in log.splitlines():
            if "Overfull \\hbox" in line or "Overfull \\vbox" in line:
                print("Research PDF layout warning: " + line, file=sys.stderr)

    print(f"Research page, LaTeX source, and PDF ready in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("pdflatex", "tectonic"), default="pdflatex")
    parser.add_argument("--output", type=Path, default=ROOT / "public")
    options = parser.parse_args()
    try:
        build(options.engine, options.output)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        parser.exit(1, f"Research build failed: {exc}\n")
