# List matDiffuseColor of a .yft's shaders (CodeWalker.Core). -Out/-From/-To can set one, but CodeWalker Save() also
# re-orders the collision bounds (on one car: 330 XML lines); ship byte patches from rsc7_patch.py instead.
param([string]$In, [string]$Out = "", [string]$From = "", [string]$To = "")
$dll = $env:INF_CW_DIR
if (-not $dll) { throw 'set INF_CW_DIR to the folder with CodeWalker.Core.dll, SharpDX.dll, SharpDX.Mathematics.dll' }
foreach ($n in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') { [void][Reflection.Assembly]::LoadFrom((Join-Path $dll $n)) }
$bytes = [IO.File]::ReadAllBytes($In)
$f = New-Object CodeWalker.GameFiles.YftFile
[CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 162)
$h = [CodeWalker.GameFiles.JenkHash]::GenHash('matdiffusecolor')
# PowerShell names are case-insensitive: $fv/$tv, not $from/$to (would overwrite the -From/-To strings)
[float[]]$fv = @(); [float[]]$tv = @()
if ($From) { $fv = $From.Split(',') | ForEach-Object { [float]$_ }; $tv = $To.Split(',') | ForEach-Object { [float]$_ } }
$changed = 0
$sg = $f.Fragment.Drawable.ShaderGroup
foreach ($s in $sg.Shaders.data_items) {
  $pl = $s.ParametersList
  for ($i = 0; $i -lt $pl.Count; $i++) {
    if ([uint32]$pl.Hashes[$i] -ne [uint32]$h) { continue }
    $v = $pl.Parameters[$i].Data
    Write-Host ("shader {0} matDiffuseColor {1:N3},{2:N3},{3:N3},{4:N3}" -f $s.Name, $v.X, $v.Y, $v.Z, $v.W)
    if ($fv.Count -eq 3 -and [Math]::Abs($v.X - $fv[0]) -lt 0.002 -and [Math]::Abs($v.Y - $fv[1]) -lt 0.002 -and [Math]::Abs($v.Z - $fv[2]) -lt 0.002) {
      $pl.Parameters[$i].Data = New-Object SharpDX.Vector4($tv[0], $tv[1], $tv[2], $v.W); $changed++
    }
  }
}
if ($Out) {
  if ($changed -eq 0) { Write-Host "nothing matched -From; not written"; exit 2 }
  [IO.File]::WriteAllBytes($Out, $f.Save()); Write-Host "changed $changed -> $Out"
}
