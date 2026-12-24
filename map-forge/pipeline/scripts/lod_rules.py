"""The LOD rules of the base game as numbers (ref). Every value is a measurement from the retail files
(lod_probe.exe + lod_measure.py, 49 ymaps and 12,653 entities around Paleto, downtown, a hill and the car-shop site;
the reference is <WORK_DIR>/job-mapkit/lod/lod_reference.json). Used by map_lod.py to build and by lod_gate.py to check.
"""

# ---- levels, in the order a parent chain climbs
LEVELS = ['HD', 'LOD', 'SLOD1', 'SLOD2', 'SLOD3', 'SLOD4']
LEVEL_NAME = {'HD': 'LODTYPES_DEPTH_HD', 'LOD': 'LODTYPES_DEPTH_LOD', 'SLOD1': 'LODTYPES_DEPTH_SLOD1', 'SLOD2': 'LODTYPES_DEPTH_SLOD2',
              'SLOD3': 'LODTYPES_DEPTH_SLOD3', 'SLOD4': 'LODTYPES_DEPTH_SLOD4', 'ORPHANHD': 'LODTYPES_DEPTH_ORPHANHD'}
LEVEL_OF = {v: k for k, v in LEVEL_NAME.items()}

# ---- ymap files: flags / contentFlags (Sollumz names: contentFlags 1 HD, 2 LOD, 4 SLOD2, 16 SLOD, 64 physics, 512 critical)
HD_YMAP = {'flags': 0, 'contentFlags': 1}           # vanilla HD ymaps: 0 / 65 (HD + physics bit), 577 for 'critical'; 1 is the house value
LOD_YMAP = {'flags': 2, 'contentFlags_lod': 2, 'contentFlags_with_slod1': 18}   # vanilla LOD ymap: flags 2, contentFlags 18 (LOD + SLOD)
SLOD2_YMAP = {'flags': 2, 'contentFlags': 20}       # vanilla SLOD2/SLOD3 ymap

# ---- entity flags (Sollumz names). Bit 3 (value 8) "LOD in parented ymap": measured set on 3,356 of 3,356 HD entities and 31 of 31
# SLOD1 entities whose parent sits in the parent ymap, clear on 2,066 of 2,066 LOD entities whose parent sits in their own ymap.
FLAG_STATIC = 32                 # house value for HD props (bit 5 "Static entity")
FLAG_PARENT_IN_PARENT_YMAP = 8
FLAG_LOD_ENTITY = 68681728       # vanilla LOD entity (2,690 of 3,011), SLOD1 68681736 = + parent in parent ymap

# ---- archetype (ytyp) flags of LOD models: 536870912 = "use ambient scale" (123 of 189), lodDist = entity lodDist (ratio 1.00 on 143 of 143)
ARCH_FLAGS_LOD = 536870912

# ---- distances in metres (vanilla medians, ranges in the reference)
HD_LOD_DIST = 180.0     # HD entity lodDist: p10 111, median 179, p90 301; unrelated to size (corr 0.00)
LOD_DIST = 400.0        # LOD entity lodDist: 400 on 80 % (p0 80, p100 1000)
SLOD1_DIST = 1000.0     # SLOD1 entity lodDist: median 1000 (750-1250)
ORPHAN_LOD_DIST = 100.0  # ORPHANHD archetype lodDist median 100
# child.lodDist == parent.childLodDist on 98.5-99 %, child.lodDist <= parent.childLodDist on 99.8-100 %, parent.childLodDist <= parent.lodDist on 100 %

# ---- who needs a parent: vanilla orphans are small (median 2.25 m, 248 triangles, p90 9 m, 925 triangles). Stricter here.
ORPHAN_MAX_DIM_M = 3.0
ORPHAN_MAX_TRIS = 500
LARGE_AREA_DIAG_M = 40.0          # vanilla LOD parents cover a median of 33 m (p90 108 m)
LARGE_AREA_TRIS = 2000
SLOD_MIN_LOD_ENTITIES = 2         # an SLOD1 entity over two or more LOD entities (vanilla SLOD1 holds 1-89 children, median 6)
SLOD_FOOTPRINT_M = 150.0

# ---- triangle budgets
LOD_OVER_HD = 0.25     # vanilla LOD model / High tris of its HD children: median 0.04, p90 0.54; default build ratio 0.12
SLOD_OVER_LOD = 0.25   # vanilla SLOD1 / LOD children tris: median 0.10, p90 0.14 (3 samples); default build ratio 0.10
LOD_MAX_TRIS = 1500    # vanilla LOD models p90 858, max 6001
SLOD_MAX_TRIS = 2500   # vanilla SLOD1 models max 2508
LOD_MIN_BUDGET = 60

# ---- drawable's own levels: High + Med (49 % of vanilla HD drawables), Low (18 %), never Very low; Med is 0.32 of High (p10 0.18, p90 0.53),
# Low 0.13 (p10 0.04, p90 0.25). dist_high p10 35 m, med p10 90 m; LOD models: one High model, all four distances 9998.
DRAWABLE_LODS = [0.34, 0.13]
DRAWABLE_DISTS = [45.0, 100.0]
NO_LOD_DIST = 9998.0

# ---- silhouette: top view at the distance the LOD takes over; one pixel = 1.069 mrad (60 degree view, 1080 lines)
PIXEL_RAD = 2 * 0.5773502691896257 / 1080.0
SILHOUETTE_IOU = 0.9
LEVEL_IOU = 0.85        # a drawable's Med/Low level against its High level, in top, front and side views
