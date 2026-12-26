#!/usr/bin/env python3
"""Build the teaching page and its two PDFs from teaching.html.

Run python3 generate_teaching.py, or use the existing generate_cv.py build.
Requires Python 3, Pandoc, and pdfLaTeX (or Tectonic).
"""

from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import argparse
import re
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
WEBSITE = "https://kianoosh-shokri.com/"


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []
        self.authors = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self.hrefs.append(attrs["href"])
        if tag == "meta" and attrs.get("name") == "author":
            self.authors.append(attrs.get("content", ""))


def extract(source, name):
    start = "<!-- TEACHING " + name + " START -->"
    end = "<!-- TEACHING " + name + " END -->"
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError("Keep one matching pair of " + name + " export comments in teaching.html.")
    first, last = source.index(start) + len(start), source.index(end)
    if first >= last:
        raise ValueError(name + " export comments are out of order.")
    return source[first:last].strip()


def export_fragment(fragment, *, statement=False):
    # The HTML remains the only content source. Drawer controls have no PDF role.
    fragment = re.sub(r"</?(?:details|summary)\b[^>]*>", "", fragment, flags=re.I)
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    if statement:
        # The PDF template already supplies the document title.
        fragment = re.sub(r"<h2\b[^>]*>.*?</h2>", "", fragment, count=1, flags=re.S | re.I)

    def absolute_link(match):
        url = match.group(2)
        if url.startswith("#") or urlsplit(url).scheme:
            return match.group(0)
        return match.group(1) + escape(urljoin(WEBSITE, url), quote=True) + match.group(3)

    return re.sub(r'(href=")([^"]+)(")', absolute_link, fragment)


def local_resources(fragment):
    reader = Links()
    reader.feed(fragment)
    resources = {}
    for href in reader.hrefs:
        url = urlsplit(href)
        if url.scheme or url.netloc or not url.path:
            continue
        relative = Path(unquote(url.path).lstrip("/"))
        path = (ROOT / relative).resolve()
        if path == ROOT or ROOT not in path.parents:
            raise ValueError("A teaching resource must be inside the website folder: " + href)
        if not path.is_file():
            raise FileNotFoundError("Upload the file linked from teaching.html: " + str(relative))
        resources[relative] = path
    return resources


def run(command, *, cwd=None, input_text=None):
    try:
        result = subprocess.run(command, cwd=cwd, input=input_text, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Required program not found: " + command[0]) from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(command[0] + " failed:\n" + "\n".join((exc.stdout or "").splitlines()[-45:])) from exc
    return result.stdout


def build(engine, output):
    if engine not in ("pdflatex", "tectonic"):
        raise ValueError("Choose pdflatex or tectonic.")
    output = Path(output).resolve()
    if output == ROOT or output in ROOT.parents:
        raise ValueError("Use a separate output directory.")
    for executable in ("pandoc", engine):
        if not shutil.which(executable):
            raise RuntimeError("Required program not found: " + executable)

    source = (ROOT / "teaching.html").read_text(encoding="utf-8")
    reader = Links()
    reader.feed(source)
    if len(reader.authors) != 1 or not reader.authors[0].strip():
        raise ValueError("Keep one nonempty author meta tag in teaching.html.")
    statement = extract(source, "STATEMENT")
    dossier = extract(source, "DOSSIER")
    resources = local_resources(dossier)

    with tempfile.TemporaryDirectory(prefix="teaching-documents-") as directory:
        temporary = Path(directory)
        for title, fragment in (("Teaching Statement", statement), ("Teaching Dossier", dossier)):
            name = title.replace(" ", "_")
            tex = temporary / (name + ".tex")
            run([
                "pandoc", "--from=html+tex_math_single_backslash", "--to=latex",
                "--standalone", "--wrap=none", "--shift-heading-level-by=-1",
                "--template", str(ROOT / "teaching-template.tex"),
                "--metadata", "title=" + title,
                "--metadata", "author=" + reader.authors[0],
                "--metadata", "website=" + WEBSITE.rstrip("/"),
                "-o", str(tex),
            ], input_text=export_fragment(fragment, statement=(title == "Teaching Statement")))
            # Keep separators portable across pdfLaTeX and XeTeX/Tectonic.
            latex = tex.read_text(encoding="utf-8")
            tex.write_text(latex.replace("·", r"\textperiodcentered{}"), encoding="utf-8")
            if engine == "tectonic":
                log = run(["tectonic", "--untrusted", "--keep-logs", "--outdir", str(temporary), str(tex)], cwd=temporary)
            else:
                command = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", tex.name]
                run(command, cwd=temporary)
                log = run(command, cwd=temporary)
            pdf = temporary / (name + ".pdf")
            if not pdf.is_file() or not pdf.stat().st_size:
                raise RuntimeError("The PDF build did not produce " + pdf.name)
            if "Overfull \\hbox" in log or "Overfull \\vbox" in log:
                print("Please review the layout of " + pdf.name)

        # Publish only after both PDFs have compiled successfully.
        output.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "teaching.html", output / "teaching.html")
        for relative, path in resources.items():
            destination = output / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
        for filename in ("Teaching_Statement.pdf", "Teaching_Statement.tex", "Teaching_Dossier.pdf", "Teaching_Dossier.tex"):
            shutil.copy2(temporary / filename, output / filename)
    print("Teaching page and both PDFs ready in " + str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("pdflatex", "tectonic"), default="pdflatex")
    parser.add_argument("--output", type=Path, default=ROOT / "public")
    options = parser.parse_args()
    try:
        build(options.engine, options.output)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        parser.exit(1, "Teaching build failed: " + str(exc) + "\n")
