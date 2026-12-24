param([Parameter(ValueFromRemainingArguments)][string[]]$Rest)
$bin = Join-Path $PSScriptRoot 'bin\decldump.dll'
if (-not (Test-Path $bin)) { & (Join-Path $PSScriptRoot 'build.ps1') }
$argv = @("`"$bin`"") + ($Rest | ForEach-Object { "`"$_`"" })
$p = Start-Process dotnet -ArgumentList $argv -NoNewWindow -PassThru
$p.PriorityClass = 'Idle'
$p.WaitForExit()
exit $p.ExitCode
