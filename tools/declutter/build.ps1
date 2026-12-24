$p = $PSScriptRoot; $bin = "$p\bin"
New-Item -ItemType Directory -Force $bin | Out-Null
$src = '<YOUR_PATH>'
foreach ($d in 'CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll') { Copy-Item "$src\$d" $bin -Force }
Copy-Item "$src\ymapindex.runtimeconfig.json" "$bin\decldump.runtimeconfig.json" -Force
$rt = 'C:\Program Files\dotnet\shared\Microsoft.NETCore.App\8.0.26'
$refs = @()
foreach ($f in Get-ChildItem $rt -Filter *.dll) { try { [Reflection.AssemblyName]::GetAssemblyName($f.FullName) | Out-Null; $refs += "-r:$($f.FullName)" } catch {} }
foreach ($d in 'CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll') { $refs += "-r:$bin\$d" }
& 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\Roslyn\csc.exe' -nologo -nostdlib+ -target:exe -langversion:latest -optimize+ -nowarn:CS8632,CS8600,CS8602,CS8603,CS8625 -out:"$bin\decldump.dll" @refs "$p\DeclDump.cs"
if ($LASTEXITCODE -ne 0) { throw "build failed" }
