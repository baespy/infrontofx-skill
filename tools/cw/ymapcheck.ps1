param(
    [Parameter(Mandatory)][string]$Dir,
    [string]$Out = 'ymapcheck.tsv',
    [string]$Gta = '',
    [string]$Cw = $env:INF_CW_DIR
)
$ErrorActionPreference = 'Stop'
trap { Write-Host "ERR line $($_.InvocationInfo.ScriptLineNumber): $($_.Exception.Message) $($_.ScriptStackTrace)"; break }
foreach ($n in 'SharpDX', 'SharpDX.Mathematics', 'CodeWalker.Core') { [void][Reflection.Assembly]::UnsafeLoadFrom("$Cw\$n.dll") }
$rows = New-Object Collections.Generic.List[string]
function Row($file, $check, $detail) { $rows.Add("$file`t$check`t$detail") }
function Fin($v) { -not ([single]::IsNaN($v) -or [single]::IsInfinity($v)) }
$names = @{}
function Hn($h) { $nn = $names[[uint32]$h.Hash]; if ($nn) { return "$nn" }; $s = $h.ToString(); if ($s) { $s } else { '0x{0:X8}' -f [uint32]$h.Hash } }

function LoadRsc($path, $type) {
    $raw = [IO.File]::ReadAllBytes($path); $copy = [byte[]]$raw.Clone()
    if ($raw.Length -lt 16 -or [BitConverter]::ToUInt32($raw, 0) -ne 0x37435352) { return $null }
    $entry = [CodeWalker.GameFiles.RpfFile]::CreateResourceFileEntry([ref]$copy, 0)
    $ms = [IO.MemoryStream]::new($raw, 16, $raw.Length - 16); $buf = New-Object IO.MemoryStream
    ([IO.Compression.DeflateStream]::new($ms, [IO.Compression.CompressionMode]::Decompress)).CopyTo($buf)
    $f = New-Object $type; $f.Load($buf.ToArray(), $entry); $f
}

$gfc = $null
if ($Gta) {
    [CodeWalker.GameFiles.GTA5Keys]::LoadFromPath($Gta, '')
    $gfc = New-Object CodeWalker.GameFiles.GameFileCache(2GB, 10, $Gta, '', $false, '')
    $gfc.LoadArchetypes = $true; $gfc.LoadVehicles = $false; $gfc.LoadPeds = $false; $gfc.LoadAudio = $false
    $gfc.EnableDlc = $true
    $gfc.Init([Action[string]]{ param($s) }, [Action[string]]{ param($e) Write-Host "gfc err: $e" })
    Write-Host "gfc inited: $($gfc.IsInited)"
}

$loadY = if ($gfc) { $gfc.GetType().GetMethod('LoadFile').MakeGenericMethod([CodeWalker.GameFiles.YmapFile]) }
$vcache = @{}
function VanillaYmap($h) {
    if (-not $gfc) { return $null }
    if ($vcache.ContainsKey($h)) { return $vcache[$h] }
    $v = $null
    try {
        $y = $gfc.GetYmap($h)
        if ($y) { [void]$loadY.Invoke($gfc, @($y)); if ($y.CMapData) { $v = $y } }
    } catch { }
    $vcache[$h] = $v; $v
}

$ytyps = Get-ChildItem $Dir -Recurse -Filter *.ytyp | Sort-Object FullName
$ours = @{}
$vanilla = @{}
$dupCount = 0
foreach ($f in $ytyps) {
    $rel = $f.FullName.Substring($Dir.Length).TrimStart('\', '/')
    try { $y = LoadRsc $f.FullName 'CodeWalker.GameFiles.YtypFile' } catch { Row $rel 'ytyp-load-fail' $_.Exception.Message; continue }
    if (-not $y) { Row $rel 'ytyp-not-rsc7' 'magic is not RSC7'; continue }
    $arr = @($y.AllArchetypes | ?{$_})
    $cnt = $y.CMapTypes.archetypes
    $d = ''
    if ($cnt.Count1 -ne $arr.Count) { $d = "archetypes Count1=$($cnt.Count1) real=$($arr.Count)" ; Row $rel 'ytyp-count-mismatch' $d }
    foreach ($a in $arr) {
        $h = [uint32]$a.Hash.Hash
        if ($a.Name) { $names[$h] = $a.Name }
        if ($ours.ContainsKey($h)) { Row $rel 'ytyp-dup-archetype' "$(Hn $a.Hash) also in $($ours[$h])"; $dupCount++ } else { $ours[$h] = $rel }
        if ($gfc -and $gfc.GetArchetype($h)) { Row $rel 'ytyp-shadows-vanilla' (Hn $a.Hash) }
        $bb0 = $a.BBMin; $bb1 = $a.BBMax
        if (-not ((Fin $bb0.X) -and (Fin $bb0.Y) -and (Fin $bb0.Z) -and (Fin $bb1.X) -and (Fin $bb1.Y) -and (Fin $bb1.Z)) -or $bb0.X -gt $bb1.X -or $bb0.Y -gt $bb1.Y -or $bb0.Z -gt $bb1.Z) { Row $rel 'ytyp-bad-bbox' "$(Hn $a.Hash) min=$bb0 max=$bb1" }
        if (-not (Fin $a.LodDist) -or $a.LodDist -le 0) { Row $rel 'ytyp-bad-loddist' "$(Hn $a.Hash) lodDist=$($a.LodDist)" }
    }
    Row $rel 'ytyp-ok-summary' "archetypes=$($arr.Count)"
}
function Resolve($h) {
    $u = [uint32]$h.Hash
    if ($ours.ContainsKey($u)) { return "ours:" + $ours[$u] }
    if ($gfc) { $a = $gfc.GetArchetype($u); if ($a) { if ($a.Name) { $names[$u] = $a.Name }; $p = ''; if ($a.Ytyp -and $a.Ytyp.RpfFileEntry) { $p = $a.Ytyp.RpfFileEntry.Path }; return "vanilla:$p" } }
    return $null
}

$ymaps = Get-ChildItem $Dir -Recurse -Filter *.ymap | Sort-Object FullName
$byName = @{}; $byRel = @{}
$loaded = @{}
foreach ($f in $ymaps) {
    $rel = $f.FullName.Substring($Dir.Length).TrimStart('\', '/')
    try { $m = LoadRsc $f.FullName 'CodeWalker.GameFiles.YmapFile' } catch { Row $rel 'ymap-load-fail' $_.Exception.Message; continue }
    if (-not $m) { Row $rel 'ymap-not-rsc7' 'magic is not RSC7'; continue }
    $loaded[$rel] = $m; $byName[[uint32]$m.CMapData.name.Hash] = $m; $byRel[[uint32]$m.CMapData.name.Hash] = $rel
}
$gdEnt = [CodeWalker.GameFiles.MetaTypes].GetMethod('GetData').MakeGenericMethod([CodeWalker.GameFiles.CEntityDef])
function ReadEnts($y) {
    $meta = $y.Meta; $list = New-Object Collections.Generic.List[object]; $bad = 0; $why = ''
    foreach ($p in [CodeWalker.GameFiles.MetaTypes]::GetPointerArray($meta, $y.CMapData.entities)) {
        $e = $null
        try {
            $bi = [int]$p.BlockID - 1
            if ($bi -lt 0 -or $bi -ge $meta.DataBlocks.Count) { throw "blockId $($p.BlockID) out of $($meta.DataBlocks.Count)" }
            $blk = $meta.DataBlocks[$bi]
            if ("$($blk.StructureNameHash)" -ne "CEntityDef") { throw "block $($p.BlockID) is $($blk.StructureNameHash)" }
            $e = $gdEnt.Invoke($null, @($meta, $p))
        } catch { $bad++; if (-not $why) { $why = $_.Exception.Message } }
        $list.Add($e)
    }
    @{ Ents = $list.ToArray(); BadPtr = $bad; BadWhy = $why }
}
$full = @{}
foreach ($rel in $loaded.Keys) { $full[$rel] = ReadEnts $loaded[$rel] }

$srcCount = @{}
foreach ($rel in $loaded.Keys | Sort-Object) {
    $m = $loaded[$rel]; $cm = $m.CMapData
    $id = $cm.instancedData; $z = [pscustomobject]@{ Count1 = 0; Count2 = 0; Pointer = 1 }
    $gl = if ($id) { $id.GrassInstanceList } else { $z }; $pl = if ($id) { $id.PropInstanceList } else { $z }; $imap = if ($id) { Hn $id.ImapLink } else { '' }
    $ents = $full[$rel].Ents; $n = $ents.Count
    if ($full[$rel].BadPtr) { Row $rel 'entity-pointer-invalid' "$($full[$rel].BadPtr) of ${n}: $($full[$rel].BadWhy)" }
    if (@($m.CEntityDefs | ?{$_}).Count -ne $n) { Row $rel 'cw-entity-read-partial' "CodeWalker loaded $(@($m.CEntityDefs | ?{$_}).Count) of $n via pointers; checks below use all $n" }
    foreach ($p in @(@('entities', $cm.entities, $n), @('containerLods', $cm.containerLods, -1), @('boxOccluders', $cm.boxOccluders, @($m.CBoxOccluders | ?{$_}).Count),
            @('occludeModels', $cm.occludeModels, @($m.COccludeModels | ?{$_}).Count), @('physicsDictionaries', $cm.physicsDictionaries, @($m.physicsDictionaries | ?{$_}).Count),
            @('timeCycleModifiers', $cm.timeCycleModifiers, @($m.CTimeCycleModifiers | ?{$_}).Count), @('carGenerators', $cm.carGenerators, @($m.CCarGens | ?{$_}).Count),
            @('grassList', $gl, @($m.GrassInstanceBatches | ?{$_}).Count), @('propList', $pl, -1))) {
        $a = $p[1]; $real = $p[2]
        if ($a.Count1 -ne $a.Count2) { Row $rel 'array-count1-ne-count2' "$($p[0]) Count1=$($a.Count1) Count2=$($a.Count2)" }
        if ($real -ge 0 -and $a.Count1 -ne $real) { Row $rel 'array-count-vs-real' "$($p[0]) stored=$($a.Count1) real=$real" }
        if ($a.Count1 -gt 0 -and $a.Pointer -eq 0) { Row $rel 'array-null-pointer' "$($p[0]) count=$($a.Count1)" }
    }
    $ext = @($cm.streamingExtentsMin, $cm.streamingExtentsMax, $cm.entitiesExtentsMin, $cm.entitiesExtentsMax)
    $bad = $false; foreach ($v in $ext) { if (-not ((Fin $v.X) -and (Fin $v.Y) -and (Fin $v.Z))) { $bad = $true } }
    if ($bad -or $cm.streamingExtentsMin.X -gt $cm.streamingExtentsMax.X -or $cm.streamingExtentsMin.Y -gt $cm.streamingExtentsMax.Y -or $cm.entitiesExtentsMin.X -gt $cm.entitiesExtentsMax.X -or $cm.entitiesExtentsMin.Y -gt $cm.entitiesExtentsMax.Y) {
        Row $rel 'extents-bad' "stream=$($cm.streamingExtentsMin)..$($cm.streamingExtentsMax) ents=$($cm.entitiesExtentsMin)..$($cm.entitiesExtentsMax)"
    }
    $parentN = -1; $parentName = ''
    if ($cm.parent.Hash -ne 0) {
        $parentName = Hn $cm.parent
        $pm = $byName[[uint32]$cm.parent.Hash]
        if ($pm) { $parentN = $full[$byRel[[uint32]$cm.parent.Hash]].Ents.Count } elseif ($gfc) { $pv = VanillaYmap ([uint32]$cm.parent.Hash); if ($pv) { $parentN = [int]$pv.CMapData.entities.Count1; $parentName = "$parentName(vanilla)" } else { $parentName = "$parentName(unknown)" } }
    }
    $kids = New-Object 'int[]' ([Math]::Max($n, 1))
    $unres = @{}; $badParent = 0; $badLod = 0; $badNum = 0; $badXform = 0; $firstBad = New-Object Collections.Generic.List[string]
    for ($i = 0; $i -lt $n; $i++) {
        $e = $ents[$i]; if (-not $e) { continue }
        $pi = $e.parentIndex
        if ($pi -ge 0 -and $parentName -eq '' -and $pi -lt $n) { $kids[$pi]++ }
    }
    for ($i = 0; $i -lt $n; $i++) {
        $e = $ents[$i]; if (-not $e) { continue }
        $r = Resolve $e.archetypeName
        $nm = Hn $e.archetypeName
        if (-not $r) { $unres[$nm] = 1 + [int]$unres[$nm] } else { $k = ($r -split '[\\/]dlc|\.rpf')[0]; $srcCount["$rel|$r"] = 1 + [int]$srcCount["$rel|$r"] }
        $pi = $e.parentIndex
        if ($pi -ne -1) {
            $inRange = $pi -ge 0 -and ($(if ($parentName -eq '') { $pi -lt $n } elseif ($parentN -ge 0) { $pi -lt $parentN } else { $true }))
            if (-not $inRange -or ($parentName -eq '' -and $pi -eq $i)) { $badParent++; if ($firstBad.Count -lt 6) { $firstBad.Add("#$i $nm parentIndex=$pi n=$n parentYmap=$parentName/$parentN") } }
            elseif ($parentName -eq '') {
                $pe = $ents[$pi]
                if (-not $pe) { } elseif ([int]$pe.lodLevel -le [int]$e.lodLevel -or [int]$e.lodLevel -eq 1) { $badLod++; if ($firstBad.Count -lt 6) { $firstBad.Add("#$i $nm lod=$($e.lodLevel) parent#$pi lod=$($pe.lodLevel)") } }
            }
        }
        elseif ([int]$e.lodLevel -ge 2 -and [int]$e.lodLevel -le 6 -and $false) { }
        if ($parentName -eq '' -and $kids[$i] -ne $e.numChildren) { $badNum++; if ($firstBad.Count -lt 6) { $firstBad.Add("#$i $nm numChildren=$($e.numChildren) counted=$($kids[$i])") } }
        $q = $e.rotation
        if (-not ((Fin $e.position.X) -and (Fin $e.position.Y) -and (Fin $e.position.Z) -and (Fin $q.X) -and (Fin $q.Y) -and (Fin $q.Z) -and (Fin $q.W) -and (Fin $e.scaleXY) -and (Fin $e.scaleZ)) -or ($q.X * $q.X + $q.Y * $q.Y + $q.Z * $q.Z + $q.W * $q.W) -lt 0.5 -or $e.scaleXY -le 0 -or $e.scaleZ -le 0) { $badXform++; if ($firstBad.Count -lt 6) { $firstBad.Add("#$i $nm xform pos=$($e.position) rot=$q scale=$($e.scaleXY)/$($e.scaleZ)") } }
        if (-not (Fin $e.lodDist) -or -not (Fin $e.childLodDist)) { $badXform++ }
    }
    if ($unres.Count) { Row $rel 'entity-unresolved-archetype' ("{0} distinct, {1} entities: {2}" -f $unres.Count, (($unres.Values | Measure-Object -Sum).Sum), ((($unres.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 8 | % { "$($_.Key)x$($_.Value)" })) -join ' ')) }
    if ($badParent) { Row $rel 'entity-parentIndex-bad' "$badParent of $n; first: $($firstBad -join ' | ')" }
    if ($badLod) { Row $rel 'entity-lodLevel-vs-parent' "$badLod of $n" }
    if ($badNum) { Row $rel 'entity-numChildren-mismatch' "$badNum of $n (counted in-file only; parentYmap='$parentName')" }
    if ($badXform) { Row $rel 'entity-bad-transform' "$badXform of $n" }
    foreach ($tc in @($m.CTimeCycleModifiers | ?{$_})) {
        if (-not ((Fin $tc.minExtents.X) -and (Fin $tc.maxExtents.X)) -or $tc.minExtents.X -gt $tc.maxExtents.X -or $tc.minExtents.Y -gt $tc.maxExtents.Y -or $tc.minExtents.Z -gt $tc.maxExtents.Z) { Row $rel 'timecycle-bad-extents' "$(Hn $tc.name) $($tc.minExtents)..$($tc.maxExtents)" }
    }
    foreach ($pd in @($m.physicsDictionaries | ?{$_})) { if ([uint32]$pd.Hash -eq 0) { Row $rel 'physdict-zero-hash' '' } }

    $gb = @($m.GrassInstanceBatches | ?{$_})
    if ($gl.Count1 -gt 0 -or $pl.Count1 -gt 0) { Row $rel 'HAS-INSTANCEDDATA' "grassBatches=$($gl.Count1) propInstances=$($pl.Count1) imapLink=$imap fileInstanced=$($gb.Count)" }
    if ($pl.Count1 -gt 0) { Row $rel 'propinstance-undecoded' "CodeWalker has no PropInstanceList type; only raw count=$($pl.Count1)" }
    $bi = 0
    foreach ($b in $gb) {
        $d = $b.Batch; $inst = @($b.Instances | ?{$_}); $r = Resolve $d.archetypeName; $nm = Hn $d.archetypeName
        $mn = $d.BatchAABB.min; $mx = $d.BatchAABB.max
        $iss = New-Object Collections.Generic.List[string]
        if (-not $r) { $iss.Add('archetype-unresolved') }
        if (-not ((Fin $mn.X) -and (Fin $mn.Y) -and (Fin $mn.Z) -and (Fin $mx.X) -and (Fin $mx.Y) -and (Fin $mx.Z))) { $iss.Add('aabb-nonfinite') }
        elseif ($mn.X -gt $mx.X -or $mn.Y -gt $mx.Y -or $mn.Z -gt $mx.Z) { $iss.Add('aabb-inverted') }
        elseif (($mx.X - $mn.X) -gt 5000 -or ($mx.Y - $mn.Y) -gt 5000) { $iss.Add('aabb-huge') }
        $ic = $d.InstanceList
        if ($ic.Count1 -le 0) { $iss.Add('instances-zero') }
        if ($ic.Count1 -ne $inst.Count) { $iss.Add("instances-count-stored=$($ic.Count1)-real=$($inst.Count)") }
        if ($ic.Count1 -ne $ic.Count2) { $iss.Add("instances-count2=$($ic.Count2)") }
        if ($d.lodDist -le 0 -or $d.lodDist -gt 2000) { $iss.Add('lodDist-odd') }
        foreach ($fv in $d.LodFadeStartDist, $d.LodInstFadeRange, $d.OrientToTerrain, $d.ScaleRange.X, $d.ScaleRange.Y, $d.ScaleRange.Z) { if (-not (Fin $fv)) { $iss.Add('float-nonfinite'); break } }
        Row $rel $(if ($iss.Count) { 'GRASS-ANOMALY' } else { 'grass-batch' }) ("#$bi arch=$nm src=$r instances=$($ic.Count1) lodDist=$($d.lodDist) fade=$($d.LodFadeStartDist)/$($d.LodInstFadeRange) aabb=$mn..$mx issues=$($iss -join ',')")
        $bi++
    }
    $vy = VanillaYmap ([uint32]$cm.name.Hash)
    $vbad = -1
    if ($vy) {
        $vp = $vy.CMapData.parent; $vpn = -1
        if ($vp.Hash -ne 0) { $vpy = VanillaYmap ([uint32]$vp.Hash); if ($vpy) { $vpn = [int]$vpy.CMapData.entities.Count1 } }
        $ve = (ReadEnts $vy).Ents; $vn = $ve.Count; $vbad = 0
        foreach ($x in $ve) { if ($x -and $x.parentIndex -ne -1 -and ($x.parentIndex -lt 0 -or $x.parentIndex -ge $(if ($vp.Hash -eq 0) { $vn } elseif ($vpn -ge 0) { $vpn } else { [int]::MaxValue }))) { $vbad++ } }
    }
    if ($vy) { $vid = $vy.CMapData.instancedData; Row $rel 'OVERRIDES-VANILLA-YMAP' "$($vy.RpfFileEntry.Path) vanillaEntities=$($vy.CMapData.entities.Count1) ours=$n vanillaGrass=$(if ($vid) { $vid.GrassInstanceList.Count1 } else { 0 }) vanillaProps=$(if ($vid) { $vid.PropInstanceList.Count1 } else { 0 }) vanillaParent=$(Hn $vy.CMapData.parent) vanillaBadParentIdx=$vbad" }
    Row $rel 'ymap-summary' "entities=$n parent=$parentName grass=$($gl.Count1) props=$($pl.Count1) lodlights=$(@($m.LODLights | ?{$_}).Count)"
}
if ($gfc) {
    $pc = 0
    foreach ($ent in @($gfc.AllYmapsDict.Values | ?{ $_.Name -match 'grass' } | select -First 600)) {
        $y = VanillaYmap ([uint32]$ent.ShortNameHash); if (-not $y) { continue }
        $g = $y.CMapData.instancedData
        if ($g -and ($g.GrassInstanceList.Count1 -gt 0 -or $g.PropInstanceList.Count1 -gt 0)) { Row 'POSITIVE-CONTROL' 'vanilla-instanced' "$($ent.Name) grass=$($g.GrassInstanceList.Count1) props=$($g.PropInstanceList.Count1) cwBatches=$(@($y.GrassInstanceBatches | ?{$_}).Count) firstArch=$(if (@($y.GrassInstanceBatches | ?{$_}).Count) { Hn $y.GrassInstanceBatches[0].Batch.archetypeName } else { '' })"; if (++$pc -ge 4) { break } }
    }
    Row 'POSITIVE-CONTROL' 'summary' "vanilla instanced ymaps found: $pc"
}
foreach ($k in $srcCount.Keys | Sort-Object) { Row ($k -split '\|')[0] 'entity-archetype-source' ("{0} x{1}" -f ($k -split '\|', 2)[1], $srcCount[$k]) }
[IO.File]::WriteAllLines($Out, $rows.ToArray(), (New-Object Text.UTF8Encoding($false)))
Write-Host "ymaps=$($loaded.Count)/$($ymaps.Count) ytyps=$($ytyps.Count) rows=$($rows.Count) -> $Out"
