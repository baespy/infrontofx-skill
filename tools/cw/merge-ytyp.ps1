param(
    [Parameter(Mandatory)][string]$Props,
    [string]$Name = 'props_merged'
)
$out = Join-Path $Props "stream\_merged\$Name.ytyp"
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
& (Join-Path $env:INF_CW_DIR 'MergeYtyp.exe') (Join-Path $Props '_ytyp_source') $out $Name
exit $LASTEXITCODE
