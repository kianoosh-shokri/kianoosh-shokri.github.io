#!/usr/bin/env python3
"""Build a static HTML site and its self-contained LaTeX and PDF CV.

Edit index.html (CV) or research.html (research statement), then run:
python3 generate_cv.py
Requires Pandoc and a LaTeX engine (pdflatex by default, or tectonic).
"""
from pathlib import Path
import argparse
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent

def extract_cv(source: str) -> str:
    """Only the marked CV region is exported; remove web-only regions."""
    start = re.findall(r"<!-- CV START[^>]*-->", source)
    if len(start) != 1 or source.count("<!-- CV END -->") != 1:
        raise ValueError("Keep exactly one CV START comment and one CV END comment.")
    content = source.split(start[0], 1)[1].split("<!-- CV END -->", 1)[0]
    if content.count("<!-- WEB ONLY START -->") != content.count("<!-- WEB ONLY END -->"):
        raise ValueError("WEB ONLY start/end comments must be paired.")
    content = re.sub(r"<!-- WEB ONLY START -->.*?<!-- WEB ONLY END -->", "", content, flags=re.S)
    if "<h1" not in content or "<h2" not in content:
        raise ValueError("The export must contain the CV name and section headings.")
    return content

def build(engine: str, output: Path) -> None:
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    fragment = extract_cv(source)
    output = output.resolve()
    if output == ROOT:
        raise ValueError("Choose a separate output directory, not the source directory.")
    with tempfile.TemporaryDirectory(prefix="academic-cv-") as td:
        tmp = Path(td)
        tex = tmp / "CV.tex"
        subprocess.run(
            ["pandoc", "--from=html", "--to=latex", "--standalone", "--wrap=none",
             "--template", str(ROOT / "cv-template.tex"),
             "--lua-filter", str(ROOT / "cv.lua"), "-o", str(tex)],
            input=fragment, text=True, check=True,
        )
        # Represent a few Unicode mathematical characters portably in both
        # pdfLaTeX and XeTeX (Tectonic).
        latex = tex.read_text(encoding="utf-8")
        latex = latex.replace("π", r"\ensuremath{\pi}").replace("−", r"\ensuremath{-}").replace("·", r"\textperiodcentered{}")
        tex.write_text(latex, encoding="utf-8")
        if engine == "tectonic":
            subprocess.run(["tectonic", "--untrusted", "--outdir", str(tmp), str(tex)], cwd=tmp, check=True)
        else:
            cmd = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "CV.tex"]
            for _ in range(2):
                subprocess.run(cmd, cwd=tmp, check=True)
        pdf = tmp / "CV.pdf"
        if not pdf.is_file() or pdf.stat().st_size == 0:
            raise RuntimeError("LaTeX did not create a PDF.")
        output.mkdir(parents=True, exist_ok=True)
        for f in ("index.html", "style.css"):
            shutil.copy2(ROOT / f, output / f)
        for f in ("CV.tex", "CV.pdf"):
            shutil.copy2(tmp / f, output / f)
        # The optional profile photograph is copied to the site only.
        if (ROOT / "profile.jpg").is_file():
            shutil.copy2(ROOT / "profile.jpg", output / "profile.jpg")
        elif (output / "profile.jpg").is_file():
            (output / "profile.jpg").unlink()
        (output / ".nojekyll").touch()
    # Research has its own source and template; the CV conversion above stays intact.
    if (ROOT / "research.html").is_file():
        from generate_research import build as build_research
        build_research(engine, output)
    # Teaching has its own source and template, with two separate PDF exports.
    if (ROOT / "teaching.html").is_file():
        from generate_teaching import build as build_teaching
        build_teaching(engine, output)
    if (ROOT / "courses.html").is_file():
        from generate_courses import build as build_courses
        build_courses(output)
    print(f"Website and CV ready in {output}")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", choices=("pdflatex", "tectonic"), default="pdflatex")
    p.add_argument("--output", type=Path, default=ROOT / "public")
    args = p.parse_args()
    build(args.engine, args.output)
