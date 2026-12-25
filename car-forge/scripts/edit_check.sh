#!/bin/bash
# Edit a game car and check it with two independent readers + renders.
# usage: edit_check.sh <car> <workdir> [paint r,g,b]        needs CAR_VANILLA (your extracts), INF_CW_DIR, BLENDER
set -e
[ $# -ge 2 ] || { sed -n '2,3p' "$0"; exit 2; }
CAR=$1; W=$2; PAINT=${3:-0.08,0.22,0.55}
V=${CAR_VANILLA:?set CAR_VANILLA to the folder with your own game car extracts}; T=$(cd "$(dirname "$0")" && pwd)
CW=${PROP_SCRIPTS:-$T/../../prop-forge/pipeline/scripts}/cw.ps1
B=${BLENDER:-blender}
mkdir -p "$W/src"; cp "$V/$CAR.yft.xml" "$V/${CAR}_hi.yft.xml" "$W/src/"
"$B" -b --factory-startup --python-exit-code 1 -P "$T/car_edit.py" -- "$W/src/$CAR.yft.xml" "$W/out" > "$W/edit.log" 2>&1
grep -E "EDIT" "$W/edit.log"
powershell -NoProfile -ExecutionPolicy Bypass -File "$CW" toxml "$W/out/native/$CAR.yft" "$W/cwread" > /dev/null
python -I "$T/carsurvey.py" "$W/survey-edit.json" "$W/cwread/$CAR.yft.xml"
python -I "$T/carsurvey.py" "$W/survey-game.json" "$V/$CAR.yft.xml"
python -I "$T/survey_diff.py" "$W/survey-game.json" "$W/survey-edit.json" || true
python -I "$T/link_check.py" "$V/$CAR.yft.xml" "$W/cwread/$CAR.yft.xml" --tol 0.05 | tail -1
"$B" -b --factory-startup --python-exit-code 1 -P "$T/carrender.py" -- "$W/out/native/$CAR.yft" "$W/render-after" --paint "$PAINT" > "$W/render-after.log" 2>&1
"$B" -b --factory-startup --python-exit-code 1 -P "$T/carrender.py" -- "$W/src/$CAR.yft.xml" "$W/render-before" --paint "$PAINT" > "$W/render-before.log" 2>&1
grep READBACK "$W"/render-*.log
