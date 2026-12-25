#!/bin/sh
cd "${INF_SERVER_ROOT:?set INF_SERVER_ROOT to the folder with server.cfg}"
timeout 240 grep -rIlF -f /tmp/decl_pat.txt --include='*.lua' --include='*.js' --include='*.json' --include='*.cfg' --exclude-dir='[studio]' --exclude-dir=node_modules --exclude-dir=stream . 2>/dev/null > /tmp/decl_dep.lst
echo "files $(wc -l < /tmp/decl_dep.lst)"
head -60 /tmp/decl_dep.lst
while read -r f; do grep -oIF -f /tmp/decl_pat.txt "$f" | sort | uniq -c | sort -rn | head -4 | sed "s|^|$f: |"; done < /tmp/decl_dep.lst | head -120
