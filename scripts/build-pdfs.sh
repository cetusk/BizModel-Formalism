#!/usr/bin/env bash
set -euo pipefail

cd /work/src

echo "=== Compiling book-en.tex (3 passes) ==="
for i in 1 2 3; do
  lualatex -interaction=nonstopmode book-en.tex > /dev/null || true
done
echo "book-en LaTeX errors: $(grep -c '^!' book-en.log || true)"
grep -A2 '^!' book-en.log | head -20 || true
pdfinfo book-en.pdf | grep -E '^(Pages|File size):'

echo "=== Compiling book.tex (3 passes) ==="
for i in 1 2 3; do
  lualatex -interaction=nonstopmode book.tex > /dev/null || true
done
echo "book LaTeX errors: $(grep -c '^!' book.log || true)"
grep -A2 '^!' book.log | head -20 || true
pdfinfo book.pdf | grep -E '^(Pages|File size):'

mkdir -p /work/docs
cp -f book.pdf /work/docs/book.pdf
cp -f book-en.pdf /work/docs/book-en.pdf

echo "=== book-en.log summary ==="
for pat in 'Reference.*undefined' 'Citation.*undefined' 'multiply defined' 'Overfull \\hbox' 'Overfull \\vbox'; do
  echo "  $pat: $(grep -c "$pat" book-en.log || true)"
done

echo "=== Running full scripts/check.py ==="
cd /work
python3 scripts/check.py
