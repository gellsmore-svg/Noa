<#
.SYNOPSIS
  Check an installed Windows research profile: the applications are the ones installed, the datasets are
  where the config says, and Ed's own doctor finds everything it needs. Changes nothing.
#>
param(
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'EdResearch'),
    [switch]$Full,
    [switch]$Json
)
Import-Module (Join-Path $PSScriptRoot 'EdResearch.psm1') -Force

$results = New-Object System.Collections.ArrayList
function Add-Check([string]$Name, [bool]$Ok, $Detail, [string]$Action) {
    [void]$results.Add([ordered]@{ name = $Name; ok = $Ok; detail = $Detail; action = $(if ($Ok) { $null } else { $Action }) })
}

$installedPath = Join-Path $Root 'config\installed.json'
if (-not (Test-Path -LiteralPath $installedPath)) {
    Add-Check 'installed' $false $installedPath 'Run Install-EdResearch.ps1 first.'
} else {
    $installed = Read-Json $installedPath
    $current = Join-Path $Root 'app\current'
    $target = (Get-Item -LiteralPath $current -ErrorAction SilentlyContinue)
    $ok = $null -ne $target -and (Test-Path -LiteralPath (Join-Path $current 'ed-witness\ed-witness.exe'))
    $pointsTo = $(if ($target -and $target.Target) { Split-Path ([string]($target.Target | Select-Object -First 1)) -Leaf } else { $null })
    $agrees = $pointsTo -eq $installed.version
    $pending = $installed.PSObject.Properties.Name -contains 'pending' -and $null -ne $installed.pending
    Add-Check 'current version' ($ok -and $agrees -and -not $pending) ([ordered]@{ recorded = $installed.version; current_points_to = $pointsTo; update_pending = $pending }) 'An update was interrupted at the switch: run Update-EdResearch.ps1 -Release with the same release to finish it, or -Rollback.'
    if ($ok) {
        $tree = Get-TreeDigest (Join-Path $Root "app\$($installed.version)")
        Add-Check 'application files' ($tree -eq $installed.app_tree) $tree 'The installed applications were changed; install the release again.'
    }
    $corpus = Get-Item -LiteralPath $installed.corpus.path -ErrorAction SilentlyContinue
    # The corpus grows with research and with renewed layers; a change is reported, not a fault.
    $present = $null -ne $corpus
    $detail = [ordered]@{ path = $installed.corpus.path; bytes = $(if ($corpus) { $corpus.Length } else { $null }); recorded_bytes = $installed.corpus.bytes;
                          changed_since_install = $(if ($corpus) { $corpus.LastWriteTimeUtc.ToString('o') -ne $installed.corpus.modified } else { $null }) }
    if ($Full -and $corpus -and $installed.corpus.sha256) { $detail.sha256_as_installed = ((Get-Sha256 $corpus.FullName) -eq $installed.corpus.sha256) }
    Add-Check 'corpus' $present $detail 'The corpus is missing: point corpus in %LOCALAPPDATA%\Ed\ed-config.json at ed-corpus.sqlite, or restore it.'
    $index = Join-Path $Root 'indexes\english-wordnet.sqlite'
    Add-Check 'english index' ((Test-Path -LiteralPath $index) -and (Get-Sha256 $index) -eq $installed.english_index_sha256) $index 'Copy the English index from the release again (Install-EdResearch.ps1 does this).'
    $lexicon = Join-Path $Root 'knowledge\biblical-lexicon'
    $tree = $(if (Test-Path -LiteralPath $lexicon) { Get-TreeDigest $lexicon } else { $null })
    Add-Check 'lexicon' ($null -ne $tree) ([ordered]@{ path = $lexicon; changed_since_install = ($tree -ne $installed.lexicon_tree_at_install); note = 'Research changes the lexicon; a change is expected, not a fault.' }) 'Restore knowledge\biblical-lexicon from backups\.'
    $witness = Join-Path $current 'ed-witness\ed-witness.exe'
    if (Test-Path -LiteralPath $witness) {
        $doctor = Invoke-Doctor $witness -Quick:(-not $Full)
        foreach ($check in $doctor.checks) { Add-Check "ed: $($check.name)" ([bool]$check.ok) $check.detail $check.action }
    }
}
$ok = -not ($results | Where-Object { -not $_.ok })
if ($Json) {
    [ordered]@{ ok = $ok; checks = $results } | ConvertTo-Json -Depth 8
} else {
    foreach ($item in $results) {
        $mark = if ($item.ok) { 'ok  ' } else { 'FAIL' }
        Write-Host "$mark $($item.name)"
        if ($item.action) { Write-Host "     -> $($item.action)" }
    }
}
if ($ok) { exit 0 } else { exit 1 }
