#!/usr/bin/env bash
# Direction 8 -- Hyperoncotic (20%/25%) versus iso-oncotic (4%/5%) albumin across early
# resuscitation and loop-diuretic de-resuscitation: a four-database target trial emulation
# and non-overlapping causal mediation study (MIMIC-IV 3.1, eICU-CRD 2.0, SICdb 1.0.8, NWICU 0.1.0).
#
# Usage:
#   cp config/paths.example.env config/paths.env   # point ICU_DATA_ROOT at your PhysioNet mirror
#   bash run_all.sh            # figures only, straight from the published aggregate results/
#   bash run_all.sh --full     # extract -> analyse -> figures (needs the credentialed databases)
#
# Stages
#   extract : extract_all_4db_icm.py   -> patient-level 4-database base/phase1/phase2 tables
#   analyse : run_causal_mediation_icm.py -> overlap weighting, non-overlapping AGReMA mediation,
#             1,000-replicate patient-cluster bootstrap -> results/ (Tables 1-4, S2-S8, master JSON)
#   figures : generate_icm_figures.py  -> Figures 1-5 and ESM Figures S1-S3

set -euo pipefail

cd "$(dirname "$0")"

if [ -f config/paths.env ]; then
  set -a
  # shellcheck disable=SC1091
  source config/paths.env
  set +a
fi

PY="${PYTHON:-python3}"
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"

if [ "${1:-}" = "--full" ]; then
  echo "[1/3] Extracting timestamp-aligned cohorts from the four raw ICU databases ..."
  "$PY" scripts/extract_all_4db_icm.py
  echo "[2/3] Running overlap weighting, non-overlapping causal mediation and 1,000-replicate bootstrap ..."
  "$PY" scripts/run_causal_mediation_icm.py
else
  echo "[1/3] Skipping extraction and modelling; using the published aggregate results/ in place."
  echo "      Run 'bash run_all.sh --full' to rebuild everything from the raw databases."
fi

echo "[3/3] Regenerating Figures 1-5 and ESM Figures S1-S3 ..."
"$PY" scripts/generate_icm_figures.py

echo "=== REPRODUCTION PIPELINE COMPLETED SUCCESSFULLY ==="
echo "Aggregate tables -> ${RESULTS_DIR:-results}/, figures -> ${FIGURES_DIR:-figures}/"