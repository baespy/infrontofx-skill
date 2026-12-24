# Re-merge myserver.props ytyp files into one.
# SOURCE: _ytyp_source/**/*.ytyp  ->  OUTPUT: stream/_merged/myserver_props_merged.ytyp
# Run this after adding/removing prop ytyp files in _ytyp_source.
$props = '<YOUR_PATH>'
$src = Join-Path $props '_ytyp_source'
$out = Join-Path $props 'stream\_merged\myserver_props_merged.ytyp'
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
& "$PSScriptRoot\MergeYtyp.exe" "$src" "$out" "myserver_props_merged"
