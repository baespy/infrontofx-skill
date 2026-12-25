# vanilla vehshare.ytd straight from the GTA V rpf (keys from the game exe) -> one .dds per texture
#   powershell -File vsrpf.ps1 -gta <your GTA V folder> -out <dir>      needs INF_CW_DIR
param([string]$gta, [string]$out)
$dll = $env:INF_CW_DIR
if (-not $dll) { throw 'set INF_CW_DIR to the folder with CodeWalker.Core.dll, SharpDX.dll, SharpDX.Mathematics.dll' }
foreach ($n in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') { [void][Reflection.Assembly]::LoadFrom((Join-Path $dll $n)) }
[CodeWalker.GameFiles.GTA5Keys]::LoadFromPath($gta, $null)
$rpf = New-Object CodeWalker.GameFiles.RpfFile((Join-Path $gta 'x64e.rpf'), 'x64e.rpf')
$rpf.ScanStructure($null, $null)
function Walk($r) { $r.AllEntries; if ($r.Children) { foreach ($c in $r.Children) { Walk $c } } }
$all = @(Walk $rpf); Write-Host "entries" $all.Count
$e = $all | Where-Object { $_.Name -eq 'vehshare.ytd' } | Select-Object -First 1
Write-Host "entry" $e.Path
$bytes = $e.File.ExtractFile($e)
$y = New-Object CodeWalker.GameFiles.YtdFile
$y.Load($bytes, $e)
New-Item -ItemType Directory -Force $out | Out-Null
$n = 0
foreach ($t in $y.TextureDict.Textures.data_items) { [IO.File]::WriteAllBytes((Join-Path $out ($t.Name.ToLower() + '.dds')), [CodeWalker.Utils.DDSIO]::GetDDSFile($t)); $n++ }
Write-Host "dumped $n"
