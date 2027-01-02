<#
.SYNOPSIS
  Update the Windows research profile to a new release, keeping research and knowledge, or roll back.
.DESCRIPTION
  1. Check the release's files against its manifest.
  2. Refuse a release that no longer reads a data format in use (that needs a migration, run and tested first).
  3. Back up knowledge, research and config (small) to backups\<time>.
  4. Install the new version beside the current one (an interruption leaves the current version in use).
  5. Run the new version's doctor against the data; switch only if it passes.
  6. Check that knowledge and research are byte-for-byte what they were before.
  -Rollback switches back to the previous version recorded at the last update.
#>
param(
    [string]$Release,
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'EdResearch'),
    [switch]$Rollback
)
Import-Module (Join-Path $PSScriptRoot 'EdResearch.psm1') -Force
$installedPath = Join-Path $Root 'config\installed.json'
$installed = Read-Json $installedPath

if ($Rollback) {
    if (-not $installed.previous) { throw 'No previous version is recorded; nothing to roll back to.' }
    if (-not (Test-Path -LiteralPath (Join-Path $Root "app\$($installed.previous)"))) { throw "Version $($installed.previous) is no longer installed." }
    $from = $installed.version
    Set-Current $Root $installed.previous
    $installed.version, $installed.previous = $installed.previous, $from
    $installed.app_tree = Get-TreeDigest (Join-Path $Root "app\$($installed.version)")
    Write-JsonAtomic $installedPath $installed
    Write-Host "Rolled back to $($installed.version)."
    exit 0
}
if (-not $Release) { throw 'Give -Release, or -Rollback.' }
$manifest = Test-ReleaseFiles $Release
$link = Get-Item -LiteralPath (Join-Path $Root 'app\current') -ErrorAction SilentlyContinue
$pointsTo = $(if ($link -and $link.Target) { Split-Path ([string]($link.Target | Select-Object -First 1)) -Leaf } else { $null })
if ($pointsTo -ne $installed.version) { Write-Host "A previous update stopped at the switch (current points to $pointsTo, the record says $($installed.version)); finishing it now." }
if ($manifest.version -eq $installed.version -and $pointsTo -eq $installed.version) { Write-Host "Already at $($manifest.version)."; exit 0 }

$missing = @()
foreach ($kind in $installed.formats.PSObject.Properties) {
    $reads = $manifest.reads.($kind.Name)
    if (-not $reads -or ($reads -notcontains $kind.Value)) { $missing += "$($kind.Name) $($kind.Value)" }
}
if ($missing.Count -gt 0) {
    Write-Host "Refused: version $($manifest.version) does not read: $($missing -join ', '). A migration must be run and tested before this update. Nothing was changed."
    exit 3
}

$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$backup = Join-Path $Root "backups\$stamp"
New-Item -ItemType Directory -Force -Path $backup | Out-Null
$before = [ordered]@{}
foreach ($part in 'knowledge', 'research', 'config') {
    Copy-Item -LiteralPath (Join-Path $Root $part) -Destination (Join-Path $backup $part) -Recurse -Force
    $before[$part] = Get-TreeDigest (Join-Path $Root $part)
}
Copy-Item -LiteralPath $installed.ed_config -Destination (Join-Path $backup 'ed-config.json') -Force
Write-JsonAtomic (Join-Path $backup 'backup.json') ([ordered]@{ from_version = $installed.version; to_version = $manifest.version; digests = $before })
Write-Host "Backed up knowledge, research and config to $backup."

$version = Install-AppVersion $Release $manifest $Root
$doctor = Invoke-Doctor (Join-Path $version 'ed-witness\ed-witness.exe') -Quick
if (-not $doctor.ok) {
    Write-Host "Refused: the new version's health check failed ($($doctor.failed -join ', ')). The current version $($installed.version) stays in use."
    foreach ($check in $doctor.checks | Where-Object { -not $_.ok }) { Write-Host "  $($check.name): $($check.action)" }
    exit 4
}
# Record the intent before the switch, so an interruption here is seen and finished next time.
$installed | Add-Member -NotePropertyName pending -NotePropertyValue ([ordered]@{ from = $installed.version; to = $manifest.version; backup = $backup }) -Force
Write-JsonAtomic $installedPath $installed
Set-Current $Root $manifest.version
$after = [ordered]@{}
foreach ($part in 'knowledge', 'research') { $after[$part] = Get-TreeDigest (Join-Path $Root $part) }
$kept = ($after.knowledge -eq $before.knowledge) -and ($after.research -eq $before.research)
$installed.previous = $installed.version
$installed.version = $manifest.version
$installed.ed = $manifest.ed
$installed.formats = $manifest.formats
$installed.app_tree = Get-TreeDigest $version
$installed.pending = $null
$installed | Add-Member -NotePropertyName last_update -NotePropertyValue ([ordered]@{ at = $stamp; backup = $backup; knowledge_and_research_unchanged = $kept }) -Force
Write-JsonAtomic $installedPath $installed
Copy-Item -LiteralPath (Join-Path $Release 'release-manifest.json') -Destination (Join-Path $Root "config\release-$($manifest.version).json") -Force
Write-Host "Updated to $($manifest.version). Knowledge and research unchanged: $kept. Roll back with -Rollback."
if ($kept) { exit 0 } else { exit 5 }
