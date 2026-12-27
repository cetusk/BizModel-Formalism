#!/usr/bin/env python3
"""Run on a Colab session via `colab exec -s bizmodel --timeout 0 -f scripts/colab-build.py`.

Pulls latest main, restores data from Drive bundle if needed, compiles JP & EN PDFs,
copies PDFs to Drive (if mounted), and runs the full scripts/check.py suite.
"""
import os
import subprocess
import sys

WS = "/content/BizModel-Formalism"
DRV = "/content/drive/MyDrive/BizModel-Formalism"
REPO_URL = "https://github.com/cetusk/BizModel-Formalism.git"


def run(cmd, cwd=None):
    print(f">>> {cmd}", flush=True)
    r = subprocess.run(cmd, shell=True, cwd=cwd)
    if r.returncode != 0:
        sys.exit(r.returncode)


if not os.path.exists(WS):
    run(f"git clone {REPO_URL} {WS}")
else:
    run("git pull --ff-only", cwd=WS)

# Restore full data/raw + data/derived from Drive archive if missing
bundle = os.path.join(DRV, "data_bundle.tar.gz")
if os.path.exists(bundle) and not os.path.exists(os.path.join(WS, "data", "derived", "A.json")):
    run(f"tar -xzf '{bundle}' -C '{WS}'")

# Ensure lualatex + Noto CJK + poppler-utils exist
if subprocess.run("which lualatex pdftotext", shell=True, stdout=subprocess.DEVNULL).returncode != 0:
    run(
        "DEBIAN_FRONTEND=noninteractive apt-get -qq update && "
        "DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends "
        "texlive-luatex texlive-lang-japanese texlive-latex-recommended "
        "texlive-latex-extra texlive-fonts-recommended texlive-fonts-extra "
        "texlive-science texlive-pictures lmodern "
        "fonts-noto-cjk fonts-noto-cjk-extra poppler-utils && fc-cache -fv > /dev/null"
    )

src_dir = os.path.join(WS, "src")
for tex in ("book-en.tex", "book.tex"):
    for _ in range(3):
        subprocess.run(
            ["lualatex", "-interaction=nonstopmode", tex],
            cwd=src_dir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

run("pdfinfo book.pdf | grep -E '^(Pages|File size):'", cwd=src_dir)
run("pdfinfo book-en.pdf | grep -E '^(Pages|File size):'", cwd=src_dir)
run("mkdir -p docs && cp -f src/book.pdf docs/book.pdf && cp -f src/book-en.pdf docs/book-en.pdf", cwd=WS)

if os.path.isdir(DRV):
    os.makedirs(os.path.join(DRV, "docs"), exist_ok=True)
    run(f"cp -f '{WS}/docs/book.pdf' '{WS}/docs/book-en.pdf' '{DRV}/docs/'")

run("python3 scripts/check.py", cwd=WS)
