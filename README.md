# Kianoosh Shokri — academic website

This is a static website for **kianoosh-shokri.com**. The only regular content file you edit is `index.html`.

## Preview locally

After extracting the ZIP, open `public/index.html` in your browser. That folder contains the generated website, PDF and LaTeX CV from the initial draft. The project source is in the top-level folder.

The source CV was your preliminary December 2026 PDF; review the dates, statuses and wording before making it public. The phone number was intentionally omitted from both the website and public CV. The institutional email is included. The PDF has a new minimalist layout, not a reconstruction of the original LaTeX template.

## Regular updates

* Edit the HTML content between the **CV START** and **CV END** comments in `index.html`. The headings, dates, lists and links are used in both the HTML and CV.
* Copy any existing `<div class="entry">…</div>` block to add another entry; change the dates and text in that block.
* The profile image and download controls are between **WEB ONLY START** and **WEB ONLY END** comments and are excluded from LaTeX and PDF.
* To add a portrait, put a file named `profile.jpg` beside `index.html` and uncomment the optional image line in the profile header.
* Website appearance is in `style.css`; PDF appearance is in `cv-template.tex`. Never edit generated `CV.tex` or `CV.pdf` for changes you want to keep.

## Publish to your existing GitHub repository

Repository: https://github.com/kianoosh-shokri/kianoosh-shokri.github.io

1. Back up the temporary homepage if you want to keep it.
2. Upload these source files at the repository root (replace the existing `index.html`): `index.html`, `style.css`, `generate_cv.py`, `cv-template.tex`, `cv.lua`, `README.md`, `.gitignore`. Optionally upload `profile.jpg`.
3. In GitHub's **Add file → Create new file** editor, enter the filename `.github/workflows/deploy.yml` and paste the contents of that file from the ZIP. Commit to `main`.
4. Go to https://github.com/kianoosh-shokri/kianoosh-shokri.github.io/settings/pages and change the build source from **Deploy from a branch** to **GitHub Actions**. Keep the configured custom domain. There is no reason to change Cloudflare DNS.
5. Go to Actions → Build academic website and CV → Run workflow, select main, and run it if it has not started automatically. When the workflow succeeds, the generated website will be live at the existing domain. Every later commit to main automatically rebuilds the CV and deploys the page.
6. Check https://kianoosh-shokri.com/CV.pdf and https://kianoosh-shokri.com/CV.tex.

Do not upload the `public/` folder or the original CV PDF: the workflow generates fresh output. Only include information you want publicly accessible. Source files in your public repository can be viewed by anyone.

## Build locally (optional, Linux)

Install Python 3, Pandoc, and a LaTeX distribution. For Ubuntu/Debian:

    sudo apt-get install pandoc texlive-latex-extra texlive-fonts-recommended lmodern

Then run from the project directory:

    python3 generate_cv.py

Open `public/index.html` to inspect the latest output. The generated source `public/CV.tex` is standalone and can also be compiled in Overleaf or by pdflatex. If you prefer Tectonic, use:

    python3 generate_cv.py --engine tectonic

The automated GitHub workflow performs the same build and publishes the resulting static files; no web server or database is required.
