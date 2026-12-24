"""put a built car into a FiveM resource pack (stream + data metas + fxmanifest).

python -I car_pack.py <build dir with native/> <ytd> <out pack dir> --name mycar --donor-model comet2
       --donor-handling COMET [--vanilla <CAR_VANILLA>] [--make NAME] [--drop-flag FLAG_BOOT_IN_FRONT]...

The metas start from the donor's real game entries (vehicles.meta, handling.meta, carvariations.ymt from
update.rpf) so every field a game car has is present; then the names change, flags that do not fit are dropped,
the mod kit becomes 0_default_modkit (the donor's kit would attach the donor's mod parts) and the texture
dictionary is parented to vehshare (generic vehicle textures).
"""
import argparse
import json
import os
import re
import shutil

ap = argparse.ArgumentParser()
ap.add_argument("build")
ap.add_argument("ytd")
ap.add_argument("out")
ap.add_argument("--name", required=True)
ap.add_argument("--donor-model", required=True)
ap.add_argument("--donor-handling", required=True)
ap.add_argument("--vanilla", default=os.environ.get("CAR_VANILLA"))
ap.add_argument("--drop-flag", action="append", default=[])
ap.add_argument("--make", default="CUSTOM")
ap.add_argument("--yft-dir", help="folder holding the final <name>.yft and <name>_hi.yft (default <build>/native)")
a = ap.parse_args()
if not a.vanilla:
    ap.error("set CAR_VANILLA or --vanilla: the folder with your own extracts of meta/vehicles.meta, meta/handling.meta, carvariations.ymt.xml")
N, NU = a.name.lower(), a.name.upper()


def block(text, open_re, what):
    m = re.search(r"(?ms)^([ \t]*)" + open_re + r".*?^\1</Item>", text)
    if not m:
        raise SystemExit("donor %s not found" % what)
    return m.group(0)


veh = open(os.path.join(a.vanilla, "meta", "vehicles.meta"), encoding="utf-8", errors="replace").read()
han = open(os.path.join(a.vanilla, "meta", "handling.meta"), encoding="utf-8", errors="replace").read()
var = open(os.path.join(a.vanilla, "carvariations.ymt.xml"), encoding="utf-8", errors="replace").read()
vi = block(veh, r"<Item>\s*<modelName>%s</modelName>" % re.escape(a.donor_model), "vehicles.meta item")
hi = block(han, r'<Item type="CHandlingData">\s*<handlingName>%s</handlingName>' % re.escape(a.donor_handling), "handling item")
ci = block(var, r"<Item>\s*<modelName>%s</modelName>" % re.escape(a.donor_model), "carvariations item")

vi = re.sub(r"<modelName>[^<]*</modelName>", "<modelName>%s</modelName>" % N, vi)
vi = re.sub(r"<txdName>[^<]*</txdName>", "<txdName>%s</txdName>" % N, vi)
vi = re.sub(r"<handlingId>[^<]*</handlingId>", "<handlingId>%s</handlingId>" % NU, vi)
vi = re.sub(r"<gameName>[^<]*</gameName>", "<gameName>%s</gameName>" % NU, vi)
vi = re.sub(r"<vehicleMakeName>[^<]*</vehicleMakeName>", "<vehicleMakeName>%s</vehicleMakeName>" % a.make, vi)
flags = re.search(r"<flags>([^<]*)</flags>", vi).group(1).split()
dropped = [f for f in flags if f in a.drop_flag]
flags = [f for f in flags if f not in a.drop_flag]
vi = re.sub(r"<flags>[^<]*</flags>", "<flags>%s</flags>" % " ".join(flags), vi)
hi = re.sub(r"<handlingName>[^<]*</handlingName>", "<handlingName>%s</handlingName>" % NU, hi)
ci = re.sub(r"<modelName>[^<]*</modelName>", "<modelName>%s</modelName>" % N, ci)
ci = re.sub(r"(?s)<kits>.*?</kits>", "<kits>\n    <Item>0_default_modkit</Item>\n   </kits>", ci)

os.makedirs(os.path.join(a.out, "stream"), exist_ok=True)
os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
X = '<?xml version="1.0" encoding="UTF-8"?>\n'
open(os.path.join(a.out, "data", "vehicles.meta"), "w", encoding="utf-8").write(
    X + "<CVehicleModelInfo__InitDataList>\n  <residentTxd>vehshare</residentTxd>\n  <residentAnims />\n  <InitDatas>\n    "
    + vi.strip() + "\n  </InitDatas>\n  <txdRelationships>\n    <Item>\n      <parent>vehshare</parent>\n      <child>%s</child>\n"
    "    </Item>\n  </txdRelationships>\n</CVehicleModelInfo__InitDataList>\n" % N)
open(os.path.join(a.out, "data", "handling.meta"), "w", encoding="utf-8").write(
    X + "<CHandlingDataMgr>\n  <HandlingData>\n    " + hi.strip() + "\n  </HandlingData>\n</CHandlingDataMgr>\n")
open(os.path.join(a.out, "data", "carvariations.meta"), "w", encoding="utf-8").write(
    X + "<CVehicleModelInfoVariation>\n  <variationData>\n   " + ci.strip() + "\n  </variationData>\n</CVehicleModelInfoVariation>\n")
open(os.path.join(a.out, "fxmanifest.lua"), "w", encoding="utf-8").write(
    "-- %s: new car built by car-pipeline (body, wheels, glass, lights, interior, bounds all new;\n"
    "-- skeleton conventions and metas from the game car %s).\n"
    "fx_version 'cerulean'\ngame 'gta5'\n\nfiles {\n    'data/vehicles.meta',\n    'data/handling.meta',\n"
    "    'data/carvariations.meta',\n}\n\ndata_file 'HANDLING_FILE' 'data/handling.meta'\n"
    "data_file 'VEHICLE_METADATA_FILE' 'data/vehicles.meta'\ndata_file 'VEHICLE_VARIATION_FILE' 'data/carvariations.meta'\n"
    % (N, a.donor_model))
for f in (N + ".yft", N + "_hi.yft"):
    shutil.copy2(os.path.join(a.yft_dir or os.path.join(a.build, "native"), f), os.path.join(a.out, "stream", f))
shutil.copy2(a.ytd, os.path.join(a.out, "stream", N + ".ytd"))
print("PACK", json.dumps({"out": a.out, "files": sorted(os.path.relpath(os.path.join(r, f), a.out).replace("\\", "/")
                                                        for r, _, fs in os.walk(a.out) for f in fs),
                          "dropped_flags": dropped, "flags": flags}))
