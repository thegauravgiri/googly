#!/usr/bin/env bash
set -euo pipefail

# Prepare a strictly non-PII curated DevFest Nepal 2026 seed bundle inside
# Googly/backend/seed_bundle/devfest-nepal-2026/ for Docker & Cloud Run deploys.
#
# Usage:
#   ./scripts/prepare-cloud-seed.sh [SOURCE_DIR]
#
# Strictly excludes: .csv, .xlsx, .git, .docs, media binaries, and raw archives.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GOOGLY_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SOURCE_DIR="${1:-/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026}"
DEST_DIR="${GOOGLY_ROOT}/backend/seed_bundle/devfest-nepal-2026"

if [[ ! -d "${SOURCE_DIR}" ]]; then
  echo "ERROR: Source seed directory not found: ${SOURCE_DIR}" >&2
  exit 1
fi

echo "==> Preparing Cloud Run seed bundle"
echo "    Source: ${SOURCE_DIR}"
echo "    Dest:   ${DEST_DIR}"

rm -rf "${DEST_DIR}"
mkdir -p "${DEST_DIR}/state" "${DEST_DIR}/context" "${DEST_DIR}/skills" "${DEST_DIR}/deliverables" "${DEST_DIR}/speaker-post"

# 1. Root governance & overview markdown
for f in AGENTS.md README.md; do
  if [[ -f "${SOURCE_DIR}/${f}" ]]; then
    cp "${SOURCE_DIR}/${f}" "${DEST_DIR}/${f}"
  fi
done

# 2. Active state & open decisions
if [[ -f "${SOURCE_DIR}/state/open-decisions.md" ]]; then
  cp "${SOURCE_DIR}/state/open-decisions.md" "${DEST_DIR}/state/open-decisions.md"
fi

# 3. Curated context/*.md ONLY (strictly excludes .csv / .xlsx)
shopt -s nullglob
for f in "${SOURCE_DIR}"/context/*.md; do
  cp "${f}" "${DEST_DIR}/context/"
done

# 4. Built-in skills/*/SKILL.md
for skill_file in "${SOURCE_DIR}"/skills/*/SKILL.md; do
  skill_name="$(basename "$(dirname "${skill_file}")")"
  mkdir -p "${DEST_DIR}/skills/${skill_name}"
  cp "${skill_file}" "${DEST_DIR}/skills/${skill_name}/SKILL.md"
done

# 5. Curated non-PII markdown deliverables (strictly excludes .csv, .xlsx, .mp4, .pdf, .docx)
for f in \
  "MLH_Buildathon_Judging_Report.md" \
  "dec5_buildathon_participant_handbook.md" \
  "dec5_buildathon_speaker_event_format_guide.md" \
  "dec5_buildathon_hosting_script.md"; do
  if [[ -f "${SOURCE_DIR}/deliverables/${f}" ]]; then
    cp "${SOURCE_DIR}/deliverables/${f}" "${DEST_DIR}/deliverables/${f}"
  fi
done

# 6. Social Studio speaker poster assets
for img in "${SOURCE_DIR}"/speaker-post/*.jpg; do
  cp "${img}" "${DEST_DIR}/speaker-post/"
done
shopt -u nullglob

# 7. Safety audit: ensure NO forbidden PII or raw archive files were copied
FORBIDDEN="$(find "${DEST_DIR}" \( -name '*.csv' -o -name '*.xlsx' -o -name '.git' -o -name '.docs' \) -print)"
if [[ -n "${FORBIDDEN}" ]]; then
  echo "ERROR: Forbidden files detected in seed bundle:" >&2
  echo "${FORBIDDEN}" >&2
  rm -rf "${DEST_DIR}"
  exit 1
fi

FILE_COUNT="$(find "${DEST_DIR}" -type f | wc -l | tr -d ' ')"
BUNDLE_SIZE="$(du -sh "${DEST_DIR}" | awk '{print $1}')"
echo "==> Seed bundle ready: ${FILE_COUNT} curated files (${BUNDLE_SIZE}) in ${DEST_DIR}"
