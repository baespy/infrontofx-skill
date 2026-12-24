"""python hides.py <declutter_cells.lua> <out hides.tsv>
The approved client-hide rows (the decor script's declutter_cells.lua) as arch, group, x, y, z for DeclBake."""
import re, sys

src = open(sys.argv[1], encoding='utf-8').read()
a0, c0 = src.index('arch = {'), src.index('cells = {')
groups = re.findall(r"'(\w+)'", src[src.index('groups = {'):a0])
arch = [(m.group(1), int(m.group(2))) for m in re.finditer(r"\{ '([^']+)', (\d+), [\d.]+ \}", src[a0:c0])]
rows = []
for m in re.finditer(r'\[(\d+)\] = \{ ([^}]*) \}', src[c0:]):
    v = m.group(2).split(',')
    assert len(v) % 4 == 0
    for i in range(0, len(v), 4):
        name, g = arch[int(v[i]) - 1]
        rows.append((name, groups[g - 1], v[i + 1], v[i + 2], v[i + 3]))
with open(sys.argv[2], 'w', encoding='utf-8', newline='\n') as f:
    f.write('arch\tgroup\tx\ty\tz\n')
    f.writelines('\t'.join(r) + '\n' for r in rows)
print(f'{len(rows)} rows, {len(arch)} archetypes, groups {groups}')
