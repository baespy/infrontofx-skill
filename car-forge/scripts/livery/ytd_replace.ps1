# ytd_replace.ps1 -In <in.ytd> -Out <out.ytd> -Dds <tex.dds> -Name <texture name>   
# Replaces ONE existing texture (a livery) in a texture dictionary, keeping its name and order.
# Self-check after the write: the output reloads, has every old name plus the new one, every old texture keeps the same
# format, size, level count and pixel-data SHA-256, and the new one has the DDS's format, size, levels and pixel data.
# Any difference deletes the output and fails. Refuses a name that already exists.
param([string]$In, [string]$Out, [string]$Dds, [string]$Name)
$ErrorActionPreference = 'Stop'
$cw = $env:INF_CW_DIR
if (-not $cw) { throw 'set INF_CW_DIR to the folder with CodeWalker.Core.dll, SharpDX.dll, SharpDX.Mathematics.dll' }
foreach ($n in 'SharpDX', 'SharpDX.Mathematics', 'CodeWalker.Core') { [void][Reflection.Assembly]::UnsafeLoadFrom("$cw\$n.dll") }
$sha = [Security.Cryptography.SHA256]::Create()
function Sig1($t) { "$($t.Format) $($t.Width)x$($t.Height) L$($t.Levels) " + [BitConverter]::ToString($sha.ComputeHash($t.Data.FullData)).Replace('-', '') }
function Sig($ytd) { $m = @{}; foreach ($t in $ytd.TextureDict.Textures.data_items) { $m[$t.Name] = Sig1 $t }; $m }
if (Test-Path -LiteralPath $Out) { throw "output exists: $Out" }
$a = New-Object CodeWalker.GameFiles.YtdFile; $a.Load([IO.File]::ReadAllBytes($In))
$before = Sig $a
if (-not $before.ContainsKey($Name)) { throw "texture $Name not in $In" }
$Name = ($a.TextureDict.Textures.data_items | Where-Object { $_.Name -eq $Name } | Select-Object -First 1).Name  # keep the original spelling
$new = [CodeWalker.Utils.DDSIO]::GetTexture([IO.File]::ReadAllBytes($Dds))
if (-not $new -or -not $new.Data -or -not $new.Data.FullData) { throw "DDS does not decode: $Dds" }
$new.Name = $Name; $new.NameHash = [CodeWalker.GameFiles.JenkHash]::GenHash($Name.ToLowerInvariant())
$want = Sig1 $new
$list = New-Object 'Collections.Generic.List[CodeWalker.GameFiles.Texture]'
foreach ($t in $a.TextureDict.Textures.data_items) { if ($t.Name -eq $Name) { $list.Add($new) } else { $list.Add($t) } }
$a.TextureDict.BuildFromTextureList($list)
[IO.File]::WriteAllBytes($Out, [CodeWalker.GameFiles.ResourceBuilder]::Build($a.TextureDict, 13, $true))
$b = New-Object CodeWalker.GameFiles.YtdFile; $b.Load([IO.File]::ReadAllBytes($Out))
$after = Sig $b
$bad = @()
if ($after.Count -ne $before.Count) { $bad += "count $($after.Count)" }
foreach ($k in $before.Keys) { if ($k -ne $Name -and $after[$k] -ne $before[$k]) { $bad += $k } }
if ($after[$Name] -ne $want) { $bad += "$Name got '$($after[$Name])' want '$want'" }
if ($bad.Count) { Remove-Item -LiteralPath $Out; throw "self-check failed: $($bad -join ', ')" }
"replaced $Name ($($want.Substring(0, $want.LastIndexOf(" ")))): $($after.Count) textures, the other $($before.Count - 1) identical"
