#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [ -f config/paths.env ]; then
  source config/paths.env
fi

if [ "${1:-}" = "--full" ]; then
  echo "[1/4] Extracting timestamp-aligned cohorts from 4 raw ICU databases..."
  python3 scripts/extract_all_4db_icm.py
  echo "[2/4] Running overlap weighting, non-overlapping causal mediation & 1,000-rep bootstrap..."
  python3 scripts/run_causal_mediation_icm.py
fi

echo "[3/4] Rebuilding ICM three-line Word tables from single-source-of-truth results/..."
python3 scripts/build_icm_word_tables.py
echo "[4/4] Regenerating all 5 Main Figures and 3 ESM Figures..."
python3 scripts/generate_icm_figures.py
echo "=== REPRODUCTION PIPELINE COMPLETED SUCCESSFULLY ==="
