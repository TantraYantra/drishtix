param(
    [Parameter(Mandatory = $true)][string]$Version,
    [Parameter(Mandatory = $true)][string]$Commit
)
# Writes release\DrishtiX-<Version>-SHA256SUMS.txt for the artifacts of one build.
# Fails (non-zero exit) if any expected artifact is missing or empty.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$release = Join-Path $root 'release'
$artifacts = @(
    "DrishtiX-$Version-Setup.exe",
    "DrishtiX-$Version-windows11-x64.zip",
    "DrishtiX-$Version-source.zip"
)

$lines = @("# DrishtiX $Version built from commit $Commit", "# SHA-256 (algorithm, size, file)")
foreach ($name in $artifacts) {
    $path = Join-Path $release $name
    if (-not (Test-Path -LiteralPath $path)) { throw "Missing artifact: $name" }
    $item = Get-Item -LiteralPath $path
    if ($item.Length -le 0) { throw "Empty artifact: $name" }
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    $lines += ("{0}  {1,12}  {2}" -f $hash, $item.Length, $name)
}

$manifest = Join-Path $release "DrishtiX-$Version-SHA256SUMS.txt"
Set-Content -LiteralPath $manifest -Value $lines -Encoding ascii
$lines | ForEach-Object { Write-Output $_ }
