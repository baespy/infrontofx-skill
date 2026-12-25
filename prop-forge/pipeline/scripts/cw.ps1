# XML <-> RSC7 binary for FiveM prop files through CodeWalker.Core (Windows PowerShell 5.1). From ref job-aurora, used by prop-pipeline (ref).
#   powershell -File cw.ps1 toxml  <file.ydr|yft|ycd|ytd|ytyp> <outDir>   -> <outDir>\<name>.xml (textures as .dds beside it)
#   powershell -File cw.ps1 frombin <file.xml> <outFile>              -> <outFile> (type from <name>.<ydr|yft|ycd|ytd|ytyp>.xml;
#   yft added in ref (cars).
#                                                                        textures are read from the folder of the xml)
param(
    [Parameter(Mandatory = $true)][ValidateSet('toxml', 'frombin')][string]$Mode,
    [Parameter(Mandatory = $true)][string]$In,
    [Parameter(Mandatory = $true)][string]$Out
)
$ErrorActionPreference = 'Stop'
$dll = $env:EZ_CW_DIR
if (-not $dll) { $dll = Join-Path $PSScriptRoot '..\..\..\tools\cw' }
foreach ($n in 'SharpDX.dll', 'SharpDX.Mathematics.dll', 'CodeWalker.Core.dll') { [void][Reflection.Assembly]::LoadFrom((Join-Path $dll $n)) }
$In = (Resolve-Path -LiteralPath $In).Path

if ($Mode -eq 'toxml') {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $Out = (Resolve-Path -LiteralPath $Out).Path
    $name = [IO.Path]::GetFileName($In)
    $ext = [IO.Path]::GetExtension($In).TrimStart('.').ToLowerInvariant()
    $bytes = [IO.File]::ReadAllBytes($In)
    switch ($ext) {
        'ydr' { $f = New-Object CodeWalker.GameFiles.YdrFile; [CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 165); $x = [CodeWalker.GameFiles.YdrXml]::GetXml($f, $Out) }
        'yft' { $f = New-Object CodeWalker.GameFiles.YftFile; [CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 162); $x = [CodeWalker.GameFiles.YftXml]::GetXml($f, $Out) }
        'ycd' { $f = New-Object CodeWalker.GameFiles.YcdFile; [CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 46); $x = [CodeWalker.GameFiles.YcdXml]::GetXml($f) }
        'ytd' { $f = New-Object CodeWalker.GameFiles.YtdFile; [CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 13); $x = [CodeWalker.GameFiles.YtdXml]::GetXml($f, $Out) }
        'ytyp' {
            $f = New-Object CodeWalker.GameFiles.YtypFile; [CodeWalker.GameFiles.RpfFile]::LoadResourceFile($f, $bytes, 2)
            $fn = ''
            $x = [CodeWalker.GameFiles.MetaXml]::GetXml($f, [ref]$fn)
        }
        default { throw "no reader for .$ext" }
    }
    $to = Join-Path $Out ($name + '.xml')
    [IO.File]::WriteAllText($to, $x, (New-Object Text.UTF8Encoding($false)))
    "$to $($x.Length) chars"
    return
}

$xmlName = [IO.Path]::GetFileName($In)
if ($xmlName -notmatch '\.(ydr|yft|ycd|ytd|ytyp)\.xml$') { throw "name the xml <name>.<ydr|yft|ycd|ytd|ytyp>.xml: $xmlName" }
$type = $Matches[1].ToLowerInvariant()
$folder = [IO.Path]::GetDirectoryName($In)
$own = Join-Path $folder ($xmlName -replace '\.(ydr|yft|ycd|ytd|ytyp)\.xml$', '')
if ((Test-Path -LiteralPath $own -PathType Container) -and @(Get-ChildItem -LiteralPath $own -Filter *.dds).Count) { $folder = $own }
$text = [IO.File]::ReadAllText($In)
switch ($type) {
    'ydr' { $data = [CodeWalker.GameFiles.XmlYdr]::GetYdr($text, $folder).Save() }
    'yft' { $data = [CodeWalker.GameFiles.XmlYft]::GetYft($text, $folder).Save() }
    'ycd' { $data = [CodeWalker.GameFiles.XmlYcd]::GetYcd($text).Save() }
    'ytd' { $data = [CodeWalker.GameFiles.XmlYtd]::GetYtd($text, $folder).Save() }
    'ytyp' {
        $doc = New-Object Xml.XmlDocument
        $doc.LoadXml($text)
        $data = [CodeWalker.GameFiles.XmlMeta]::GetData($doc, [CodeWalker.GameFiles.MetaFormat]::RSC, $folder)
    }
}
if (-not $data -or $data.Length -lt 16) { throw "no data built from $In" }
$dir = [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($Out))
New-Item -ItemType Directory -Force -Path $dir | Out-Null
[IO.File]::WriteAllBytes([IO.Path]::GetFullPath($Out), $data)
"$Out $($data.Length) bytes"
