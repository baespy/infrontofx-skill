"""car-forge self-test. Builds a whole car from the default body profile on the game car comet2 and runs every
offline check:

  1. the Sollumz link-attachment patch still applies (an add-on update that changes the function breaks it loudly)
  2. car_build.py: 27 parts, 17 bounds, export written
  3. CodeWalker read-back of the base file: 4 vehicle glass windows (T2/T3 regressions show as 0), bone tags
  4. cwxml_split.py + CodeWalker re-save: no geometry above 5000 vertices, survey unchanged (DIFFS 0), link diffs 0
  5. car_harness.py against comet2 itself (calibrated in this run): RESULT PASS
  6. the arch guard refuses a profile whose bonnet sits inside the wheel-arch cutter
  7. detail set 2 (data/spec-detail2.json): 27 parts / 17 bounds, trim really dark, steer overlap no worse than comet2's

    python -I selftest.py [work dir]          prints one "car-forge selftest ok ..." line, exit 0, when all pass
Needs CAR_VANILLA with your own extracts: comet2.yft(.xml), comet2_hi, meta/handling.meta (reference.md, Sources),
INF_CW_DIR (CodeWalker DLLs), BLENDER (or blender on PATH) and the prop pipeline beside this one.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if set(sys.argv[1:]) & {"-h", "--help"}:
    print(__doc__)
    sys.exit(0)
BL = os.environ.get("BLENDER") or shutil.which("blender")
VAN = os.environ.get("CAR_VANILLA")
CW = os.path.join(os.environ.get("PROP_SCRIPTS") or os.path.join(HERE, "..", "..", "prop-forge", "pipeline", "scripts"), "cw.ps1")
if not BL or not VAN or not os.path.isfile(CW):
    sys.exit("car-forge selftest: set CAR_VANILLA, then run it with node scripts/pipeline.mjs car selftest")
t0 = time.time()
work = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="carpipe-")
os.makedirs(work, exist_ok=True)
fails, notes = [], []


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def blender(script, *args):
    return run([BL, "-b", "--factory-startup", "--python-exit-code", "1", "-P", os.path.join(HERE, script), "--"] + list(args), timeout=900)


def cw(mode, src, dst):
    r = run([shutil.which('powershell') or shutil.which('pwsh') or 'powershell', "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", CW, mode, src, dst], timeout=300)
    if r.returncode:
        fails.append("cw %s %s: %s" % (mode, os.path.basename(src), (r.stderr or r.stdout)[-200:]))


donor = os.path.join(VAN, "comet2.yft.xml")
if not os.path.isfile(donor):
    print("car-forge selftest FAIL: no donor %s (extract it, reference.md Sources)" % donor)
    sys.exit(1)
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "carshape.py"), encoding="utf-8").read()
i = src.index("DEFAULT_PROFILE")
ns = {}
exec(src[i:src.index("\n}", i) + 2], ns)
prof = ns["DEFAULT_PROFILE"]
spec = {"name": "cpselft", "donor": donor, "out": os.path.join(work, "build")}
json.dump(spec, open(os.path.join(work, "spec.json"), "w"))
r = blender("car_build.py", os.path.join(work, "spec.json"))
out = r.stdout + r.stderr
if "CARKIT link-cg patch: patched" not in out:
    fails.append("Sollumz link-cg patch did not apply")
m = re.search(r"BUILD lods (\{.*?\}) parts (\d+) bounds (\d+)", out)
if not m:
    fails.append("car_build: no BUILD line: %s" % out[-300:])
else:
    notes.append("build parts %s bounds %s" % (m.group(2), m.group(3)))
    if (m.group(2), m.group(3)) != ("27", "17"):
        fails.append("car_build parts/bounds %s/%s, expected 27/17" % (m.group(2), m.group(3)))
nat = os.path.join(work, "build", "native")
if not fails:
    for d in ("x", "s", "rb", "rs"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    for f in ("cpselft", "cpselft_hi"):
        cw("toxml", os.path.join(nat, f + ".yft"), os.path.join(work, "x"))
        r = run([sys.executable, "-I", os.path.join(HERE, "cwxml_split.py"), os.path.join(work, "x", f + ".yft.xml"),
                 os.path.join(work, "s", f + ".yft.xml")])
        mm = re.search(r"'max_after': (\d+)", r.stdout)
        if not mm or int(mm.group(1)) > 5000:
            fails.append("split %s: %s" % (f, r.stdout.strip()[-150:]))
        cw("frombin", os.path.join(work, "s", f + ".yft.xml"), os.path.join(work, f + ".yft"))
        cw("toxml", os.path.join(work, f + ".yft"), os.path.join(work, "rs"))
    run([sys.executable, "-I", os.path.join(HERE, "carsurvey.py"), os.path.join(work, "before.json"),
         os.path.join(work, "x", "cpselft.yft.xml")])
    r = run([sys.executable, "-I", os.path.join(HERE, "carsurvey.py"), os.path.join(work, "after.json"),
             os.path.join(work, "rs", "cpselft.yft.xml")])
    wm = re.search(r"windows (\d+)", r.stdout)
    notes.append("windows %s" % (wm.group(1) if wm else "?"))
    if not wm or wm.group(1) != "4":
        fails.append("vehicle windows %s, expected 4 (vertex group names or window bounds broke)" % (wm.group(1) if wm else "?"))
    r = run([sys.executable, "-I", os.path.join(HERE, "survey_diff.py"), os.path.join(work, "before.json"), os.path.join(work, "after.json")])
    if "DIFFS 0" not in r.stdout:
        fails.append("re-save changed the car: %s" % r.stdout[-200:])
    r = run([sys.executable, "-I", os.path.join(HERE, "link_check.py"), os.path.join(work, "x", "cpselft.yft.xml"),
             os.path.join(work, "rs", "cpselft.yft.xml"), "--tol", "0.001"])
    if "LINK_DIFFS 0" not in r.stdout:
        fails.append("re-save moved link attachments: %s" % r.stdout[-150:])
    # harness reads the handling numbers it needs from a handling.meta: write a minimal one from the reference car
    hm = os.path.join(work, "handling.meta")
    open(hm, "w").write('<CHandlingDataMgr><HandlingData><Item type="CHandlingData"><handlingName>CPSELFT</handlingName>'
                        '<fSteeringLock value="43.0" /><fSuspensionUpperLimit value="0.09" /><fSuspensionLowerLimit value="-0.14" />'
                        '</Item></HandlingData></CHandlingDataMgr>')
    calib = os.path.join(work, "calib-comet2.json")
    blender("car_harness.py", donor, os.path.join(VAN, "meta", "handling.meta"), calib, "--handling-name", "COMET")
    r = blender("car_harness.py", os.path.join(work, "cpselft.yft"), hm, os.path.join(work, "harness.json"), "--ref", calib)
    res = re.search(r"HARNESS RESULT (\w+)", r.stdout)
    notes.append("harness %s" % (res.group(1) if res else "?"))
    if not res or res.group(1) != "PASS":
        fails.append("harness: %s" % "; ".join(ln for ln in r.stdout.splitlines() if "HARNESS FAIL" in ln)[:300])
# arch guard negative case: bonnet dropped 6 cm over the front wheels must be refused before export
low = copy.deepcopy(prof)
low["ztop"] = [(y, z - 0.06 if 0.8 <= y <= 1.6 else z) for y, z in low["ztop"]]
low["zbelt"] = [(y, z - 0.06 if 0.8 <= y <= 1.6 else z) for y, z in low["zbelt"]]
json.dump({"name": "cpguard", "donor": donor, "out": os.path.join(work, "guard"), "profile": low}, open(os.path.join(work, "guard.json"), "w"))
r = blender("car_build.py", os.path.join(work, "guard.json"))
if "PROFILE REFUSED" not in r.stdout + r.stderr or os.path.isdir(os.path.join(work, "guard", "native")):
    fails.append("arch guard did not refuse a bonnet inside the cutter")
else:
    notes.append("arch guard refuses")
# detail set 2: recessed lamps, grille, diffuser, steering room
spec2 = json.load(open(os.path.join(HERE, "..", "data", "spec-detail2.json"), encoding="utf-8"))
spec2.update(name="cpdet2", donor=donor, out=os.path.join(work, "det2"))
json.dump(spec2, open(os.path.join(work, "det2.json"), "w"))
r = blender("car_build.py", os.path.join(work, "det2.json"))
m = re.search(r"BUILD lods (\{.*?\}) parts (\d+) bounds (\d+)", r.stdout)
if not m or (m.group(2), m.group(3)) != ("27", "17"):
    fails.append("detail set 2 build: %s" % ((r.stdout + r.stderr)[-300:] if not m else m.group(0)[-40:]))
else:
    trim = json.load(open(os.path.join(work, "det2", "build_manifest.json")))["trim_faces"]
    if min(trim.values()) < 10:
        fails.append("detail set 2 has no dark trim: %s" % trim)
    hm = os.path.join(work, "handling.meta")
    calib = os.path.join(work, "calib-comet2.json")
    if os.path.isfile(calib):
        hm = os.path.join(work, "handling.meta")
        r = blender("car_harness.py", os.path.join(work, "det2", "native", "cpdet2.yft"), hm, os.path.join(work, "harness2.json"),
                    "--ref", calib)
        res, worst = re.search(r"HARNESS RESULT (\w+)", r.stdout), re.search(r"'overlaps': (\d+)", r.stdout)
        ref_msg = " ".join(c["msg"] for c in json.load(open(calib))["checks"] if c["check"] == "steer")
        donor = re.search(r"'overlaps': (\d+)", ref_msg)
        donor_worst = int(donor.group(1)) if donor else 0
        notes.append("detail2 harness %s, worst steer overlap %s" % (res.group(1) if res else "?", worst.group(1) if worst else "?"))
        if not res or res.group(1) != "PASS" or (int(worst.group(1)) if worst else 0) > donor_worst:
            fails.append("detail set 2 harness: %s" % notes[-1])
if fails:
    print("car-forge selftest FAIL: " + " | ".join(fails))
    sys.exit(1)
if len(sys.argv) <= 1:
    shutil.rmtree(work, ignore_errors=True)
print("car-forge selftest ok (%s; %.0f s)" % (", ".join(notes), time.time() - t0))
