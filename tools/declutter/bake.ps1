param([Parameter(ValueFromRemainingArguments)][string[]]$Rest)
$bin = Join-Path $PSScriptRoot 'bin\declbake.dll'
if (-not (Test-Path $bin)) { & (Join-Path $PSScriptRoot 'build_bake.ps1') }
& dotnet $bin @Rest
exit $LASTEXITCODE
