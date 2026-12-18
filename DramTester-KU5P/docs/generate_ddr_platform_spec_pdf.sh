#!/usr/bin/env bash
set -euo pipefail
# ------------------------------------------------------------
# DramTester-KU5P DDR platform specification -> DOCX + PDF
# ------------------------------------------------------------
# Copy this script beside a new document unit and change only DOC, REV and
# OUTPUT_BASENAME. Mechanics: vault/handbook/authoring/doc-generation.md.
# --style routes the PDF through LibreOffice; the LoF/LoT/LoW lists come from
# the styles YAML `lists:` block, not from CLI flags.
# ------------------------------------------------------------
REV="0.2"
DOC="ddr_platform_spec"
ASSETS="${DOC}/assets"
INDEX="${DOC}/${DOC}_index.md"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git -C "${SCRIPT_DIR}" rev-parse --show-toplevel)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    -r|--rev) REV="${2:?missing --rev value}"; shift 2;;
    -h|--help) echo "Usage: $0 [--rev <version>]"; exit 0;;
    *) echo "Error: unknown argument '$1'" >&2; exit 1;;
  esac
done

OUTPUT_BASENAME="DramTester_DDR_Platform_Spec_v${REV}"
cd "${SCRIPT_DIR}"
echo "Generating ${OUTPUT_BASENAME}.docx/.pdf from ${INDEX}"

python3 "${REPO_ROOT}/bin/md_to_docx.py" \
  "${INDEX}" "${OUTPUT_BASENAME}.docx" \
  --style "${DOC}/${DOC}_styles.yaml" \
  --title-page "${DOC}/title.md" \
  --expand-index --skip-index-content \
  --toc --number-sections \
  --pdf --pagebreak --narrow-margins \
  --assets-dir "${ASSETS}" \
  --assets-dir "${ASSETS}/images" \
  --assets-dir "${ASSETS}/graphviz" \
  --quiet

echo "Done: ${OUTPUT_BASENAME}.docx and ${OUTPUT_BASENAME}.pdf"
