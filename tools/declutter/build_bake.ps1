$p = $PSScriptRoot; $bin = "$p\bin"
New-Item -ItemType Directory -Force $bin | Out-Null
$src = $env:INF_CW_DIR
if (-not $src) { throw 'start it with: node scripts/pipeline.mjs tools declutter/build_bake' }
foreach ($d in 'CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll') { Copy-Item "$src\$d" $bin -Force }
$rt = Get-ChildItem "$env:ProgramFiles\dotnet\shared\Microsoft.NETCore.App" -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' -and [version]$_.Name -ge [version]'8.0.0' } | Sort-Object { [version]$_.Name } | Select-Object -Last 1
if (-not $rt) { throw 'needs the .NET 8 runtime or newer' }
$csc = Get-ChildItem "$env:ProgramFiles\Microsoft Visual Studio", "${env:ProgramFiles(x86)}\Microsoft Visual Studio", "$env:ProgramFiles\dotnet\sdk" -Recurse -Filter csc.exe -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match 'Roslyn' } | Select-Object -First 1
if (-not $csc) { throw 'needs the C# compiler of Visual Studio Build Tools' }
$major = ([version]$rt.Name).Major
[IO.File]::WriteAllText("$bin\declbake.runtimeconfig.json", ('{"runtimeOptions":{"tfm":"net' + $major + '.0","framework":{"name":"Microsoft.NETCore.App","version":"' + $major + '.0.0"}}}'))
$refs = @()
foreach ($f in Get-ChildItem $rt.FullName -Filter *.dll) { try { [Reflection.AssemblyName]::GetAssemblyName($f.FullName) | Out-Null; $refs += "-r:$($f.FullName)" } catch {} }
foreach ($d in 'CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll') { $refs += "-r:$bin\$d" }
& $csc.FullName -nologo -nostdlib+ -target:exe -langversion:latest -optimize+ -nowarn:CS8632,CS8600,CS8602,CS8603,CS8625 -out:"$bin\declbake.dll" @refs "$p\DeclBake.cs"
if ($LASTEXITCODE -ne 0) { throw "build failed" }
