#!/usr/bin/env bash
# After car_build.py (or car_edit.py): make the game files, check them, render them.
#   car_finish.sh <build dir with native/> <name> <ytd> <out dir> <donor model> <donor handling> <calibration harness.json> [paint r,g,b] [--drop-flag F]...
# <calibration harness.json> = car_harness.py run on the donor game car itself (see SKILL.md). Needs CAR_VANILLA and EZ_CW_DIR.
# Steps (each writes into <out dir>):
#   1. CodeWalker re-save with geometries split at 5000 vertices (cwxml_split.py) -> yft/
#   2. resource pack (car_pack.py) -> pack/<name>/
#   3. CodeWalker read-back + survey of the final files -> rb/, survey.json
#   4. drive harness against the game car (car_harness.py, Sollumz import) -> harness.json
#   5. renders of the final yft (carrender.py, Sollumz import) -> render/
# Exit 0 only if the harness has no FAIL.
set -u
[ $# -ge 7 ] || { sed -n '2,12p' "$0"; exit 2; }
BUILD=$1; NAME=$2; YTD=$3; OUT=$4; DONOR=$5; DHAND=$6; REF=$7; PAINT=${8:-0.55,0.04,0.04}
shift 8 2>/dev/null || shift $#
T=$(cd "$(dirname "$0")" && pwd)
BL=${BLENDER:-blender}
command -v "$BL" >/dev/null || { echo "set BLENDER to the Blender executable"; exit 2; }
CWPS=${PROP_SCRIPTS:-$T/../../prop-forge/pipeline/scripts}/cw.ps1; [ -f "$CWPS" ] || { echo "cw.ps1 not found: copy the prop-pipeline skill beside this one or set PROP_SCRIPTS"; exit 2; }
CW="powershell -NoProfile -ExecutionPolicy Bypass -File $CWPS"
mkdir -p "$OUT/yft/x" "$OUT/yft/s" "$OUT/rb"
for f in "$NAME" "${NAME}_hi"; do
  $CW toxml "$BUILD/native/$f.yft" "$OUT/yft/x" >/dev/null || { echo "FINISH FAIL toxml $f"; exit 1; }
  python -I "$T/cwxml_split.py" "$OUT/yft/x/$f.yft.xml" "$OUT/yft/s/$f.yft.xml" || exit 1
  $CW frombin "$OUT/yft/s/$f.yft.xml" "$OUT/yft/$f.yft" >/dev/null || { echo "FINISH FAIL frombin $f"; exit 1; }
  $CW toxml "$OUT/yft/$f.yft" "$OUT/rb" >/dev/null || { echo "FINISH FAIL read-back $f"; exit 1; }
done
python -I "$T/carsurvey.py" "$OUT/survey.json" "$OUT/rb/$NAME.yft.xml" "$OUT/rb/${NAME}_hi.yft.xml"
rm -rf "$OUT/pack"
python -I "$T/car_pack.py" "$BUILD" "$YTD" "$OUT/pack/$NAME" --name "$NAME" --donor-model "$DONOR" --donor-handling "$DHAND" --yft-dir "$OUT/yft" "$@" | cut -c1-200
"$BL" -b --factory-startup --python-exit-code 1 -P "$T/car_harness.py" -- "$OUT/pack/$NAME/stream/$NAME.yft" "$OUT/pack/$NAME/data/handling.meta" "$OUT/harness.json" --ref "$REF" 2>&1 | grep -E "^HARNESS" | cut -c1-220
"$BL" -b --factory-startup --python-exit-code 1 -P "$T/carrender.py" -- "$OUT/pack/$NAME/stream/$NAME.yft" "$OUT/render" --paint "$PAINT" > "$OUT/render.log" 2>&1
grep -E "READBACK" "$OUT/render.log"
python -I -c "import json,sys; c=json.load(open(sys.argv[1]))['checks']; sys.exit(any(x['result']=='FAIL' for x in c))" "$OUT/harness.json" \
  && { echo "FINISH PASS $OUT"; exit 0; } || { echo "FINISH FAIL $OUT"; exit 1; }
