#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
output="${OTA_REPORT_OUTPUT:-../work/report-final-review}"
document=report_project_2stage_OTA
mkdir -p -- "$output"
output=$(realpath -- "$output")

compile() {
    local pass=$1
    if ! pdflatex -recorder -interaction=nonstopmode -halt-on-error \
        -output-directory="$output" "$document.tex" > "$output/latex-pass$pass.log" 2>&1; then
        tail -40 "$output/latex-pass$pass.log" >&2
        return 1
    fi
}

compile 1
if ! biber --input-directory "$output" --output-directory "$output" \
    "$document" > "$output/biber.log" 2>&1; then
    tail -40 "$output/biber.log" >&2
    exit 1
fi
compile 2
compile 3
printf '%s\n' "$output/$document.pdf"
