$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$archiveRoot = Join-Path $root 'archive'
$candidates = [System.Collections.Generic.List[object]]::new()

function Add-ExactTreeCopies([string]$sourceRelative, [string]$canonicalRelative, [string]$excludePattern = '') {
    $sourceRoot = Join-Path $root $sourceRelative
    $canonicalRoot = Join-Path $root $canonicalRelative
    if (-not (Test-Path -LiteralPath $sourceRoot -PathType Container)) { return }
    Get-ChildItem -LiteralPath $sourceRoot -File -Recurse | ForEach-Object {
        if ($excludePattern -and $_.FullName -like (Join-Path $sourceRoot $excludePattern)) { return }
        $relative = $_.FullName.Substring($sourceRoot.Length).TrimStart([char]92)
        $canonical = Join-Path $canonicalRoot $relative
        if (-not (Test-Path -LiteralPath $canonical -PathType Leaf)) { return }
        $sourceHash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        $canonicalHash = (Get-FileHash -LiteralPath $canonical -Algorithm SHA256).Hash
        if ($sourceHash -eq $canonicalHash) {
            $sourceRelativePath = $_.FullName.Substring($root.Length + 1)
            $archivePath = Join-Path $archiveRoot $sourceRelativePath
            $candidates.Add([pscustomobject]@{ Source=$_.FullName; Canonical=$canonical; Archive=$archivePath; SHA256=$sourceHash })
        }
    }
}

Add-ExactTreeCopies 'data-hcp\data' 'data' 'notebooks\*'
Add-ExactTreeCopies 'data-hcp\data\notebooks' 'notebooks'
Add-ExactTreeCopies 'data-hcp\tests' 'tests'
Add-ExactTreeCopies 'data-hcp\reports' 'reports'
Add-ExactTreeCopies 'data-hcp\verification' 'data\raw\education\verification'

$rootPairs = @(
    @{ Source='data-hcp\verification_google_maps_709.csv'; Canonical='data\verification_google_maps_709.csv' },
    @{ Source='data-hcp\controle_geographique_709.csv'; Canonical='data\controle_geographique_709.csv' },
    @{ Source='data-hcp\provinces_ttah.geojson'; Canonical='data\external\provinces_ttah.geojson' }
)
foreach ($pair in $rootPairs) {
    $source = Join-Path $root $pair.Source
    $canonical = Join-Path $root $pair.Canonical
    if ((Test-Path -LiteralPath $source -PathType Leaf) -and (Test-Path -LiteralPath $canonical -PathType Leaf)) {
        $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        $canonicalHash = (Get-FileHash -LiteralPath $canonical -Algorithm SHA256).Hash
        if ($sourceHash -eq $canonicalHash) {
            $candidates.Add([pscustomobject]@{ Source=$source; Canonical=$canonical; Archive=(Join-Path $archiveRoot $pair.Source); SHA256=$sourceHash })
        }
    }
}

foreach ($item in $candidates) {
    if (-not $item.Archive.StartsWith($archiveRoot, [System.StringComparison]::OrdinalIgnoreCase)) { throw "Archive path outside archive/: $($item.Archive)" }
    if (Test-Path -LiteralPath $item.Archive) { throw "Archive destination already exists: $($item.Archive)" }
}

$manifestPath = Join-Path $archiveRoot 'duplicate_file_migration.csv'
$newManifestRows = foreach ($item in $candidates) {
    [pscustomobject]@{
        source = $item.Source.Substring($root.Length + 1).Replace('\','/')
        canonical = $item.Canonical.Substring($root.Length + 1).Replace('\','/')
        archive = $item.Archive.Substring($root.Length + 1).Replace('\','/')
        sha256 = $item.SHA256
    }
}
$manifestRows = @()
if (Test-Path -LiteralPath $manifestPath) { $manifestRows += Import-Csv -LiteralPath $manifestPath }
$manifestRows += $newManifestRows
if ($manifestRows) { $manifestRows | Export-Csv -LiteralPath $manifestPath -NoTypeInformation -Encoding UTF8 }

foreach ($item in $candidates) {
    $currentSourceHash = (Get-FileHash -LiteralPath $item.Source -Algorithm SHA256).Hash
    $currentCanonicalHash = (Get-FileHash -LiteralPath $item.Canonical -Algorithm SHA256).Hash
    if ($currentSourceHash -ne $item.SHA256 -or $currentCanonicalHash -ne $item.SHA256) { throw "Hash changed before move: $($item.Source)" }
    $parent = Split-Path -Parent $item.Archive
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    Move-Item -LiteralPath $item.Source -Destination $item.Archive
}

Write-Output "Archived exact duplicate files: $($candidates.Count)"
Write-Output "Manifest: $($manifestPath.Substring($root.Length + 1))"
