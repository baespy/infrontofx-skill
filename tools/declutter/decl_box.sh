#!/bin/sh
set -e
cd <YOUR_FIVEM_SERVER>
find resources -name '*.ymap' -type f | sort > /tmp/decl_ymaps.lst
find resources \( -name '*lodlights*.ymap' -o -name '*distantlights*.ymap' \) -type f | wc -l > /tmp/decl_lodlights.cnt
tar czf /tmp/decl_ymaps.tgz -T /tmp/decl_ymaps.lst server.cfg
wc -l < /tmp/decl_ymaps.lst
cat /tmp/decl_lodlights.cnt
sha256sum /tmp/decl_ymaps.tgz
ls -la /tmp/decl_ymaps.tgz
