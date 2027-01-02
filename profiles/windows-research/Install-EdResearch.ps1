<#
.SYNOPSIS
  Install Noa's Windows research profile from a release folder: Ed's explorer, command line and MCP,
  with the English index and the biblical lexicon, over an existing corpus. No MongoDB, no Python.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File Install-EdResearch.ps1 -Release C:\Downloads\ed-release -Corpus C:\Users\me\ed-data\ed-corpus.sqlite
#>
param(
    [Parameter(Mandatory = $true)][string]$Release,
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'EdResearch'),
    [Parameter(Mandatory = $true)][string]$Corpus,
    [switch]$HashCorpus,
    [switch]$NoShortcut
)
Import-Module (Join-Path $PSScriptRoot 'EdResearch.psm1') -Force

if (-not (Test-Path -LiteralPath $Corpus)) { throw "no corpus at $Corpus. Give -Corpus the path of ed-corpus.sqlite." }
$manifest = Test-ReleaseFiles $Release
Write-Host "Release $($manifest.version) (Ed $($manifest.ed.commit.Substring(0,7))): files match their manifest."

foreach ($folder in 'app', 'datasets', 'indexes', 'knowledge', 'config', 'research\workspaces', 'research\exercises', 'backups') {
    New-Item -ItemType Directory -Force -Path (Join-Path $Root $folder) | Out-Null
}
$version = Install-AppVersion $Release $manifest $Root
Set-Current $Root $manifest.version
Write-Host "Applications in $version; app\current points to it."

$index = Join-Path $Root 'indexes\english-wordnet.sqlite'
if (-not (Test-Path -LiteralPath $index) -or (Get-Sha256 $index) -ne $manifest.files.english_index.sha256) {
    Copy-Item -LiteralPath (Join-Path $Release $manifest.files.english_index.file) -Destination $index -Force
}
$lexicon = Join-Path $Root 'knowledge\biblical-lexicon'
if (Test-Path -LiteralPath $lexicon) {
    Write-Host "Kept the existing lexicon in $lexicon (knowledge is never replaced by an install)."
} else {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $Release $manifest.files.lexicon.file), $lexicon)
}

$configPath = Write-EdConfig $Root (Resolve-Path -LiteralPath $Corpus).Path
$witness = Join-Path $Root 'app\current\ed-witness\ed-witness.exe'
Write-JsonAtomic (Join-Path $Root 'config\mcp-client.json') ([ordered]@{ mcpServers = [ordered]@{ ed = [ordered]@{ command = $witness; args = @('mcp') } } })
$shortcut = $null
if (-not $NoShortcut) { $shortcut = New-Shortcut $Root }

$corpusItem = Get-Item -LiteralPath $Corpus
$corpusRecord = [ordered]@{ path = $corpusItem.FullName; bytes = $corpusItem.Length; modified = $corpusItem.LastWriteTimeUtc.ToString('o'); sha256 = $null }
if ($HashCorpus) { $corpusRecord.sha256 = Get-Sha256 $Corpus }
$doctor = Invoke-Doctor $witness -Quick
$installed = [ordered]@{
    format      = 'noa-installed/1'
    profile     = 'windows-research'
    version     = $manifest.version
    previous    = $null
    installed   = (Get-Date).ToUniversalTime().ToString('o')
    ed          = $manifest.ed
    formats     = $manifest.formats
    app_tree    = (Get-TreeDigest $version)
    corpus      = $corpusRecord
    english_index_sha256 = $manifest.files.english_index.sha256
    lexicon_tree_at_install = (Get-TreeDigest $lexicon)
    ed_config   = $configPath
    shortcut    = $shortcut
    doctor_ok   = $doctor.ok
}
Write-JsonAtomic (Join-Path $Root 'config\installed.json') $installed
Copy-Item -LiteralPath (Join-Path $Release 'release-manifest.json') -Destination (Join-Path $Root "config\release-$($manifest.version).json") -Force
foreach ($check in $doctor.checks) {
    $mark = if ($check.ok) { 'ok  ' } else { 'FAIL' }
    Write-Host "$mark $($check.name)"
    if ($check.action) { Write-Host "     -> $($check.action)" }
}
if ($doctor.ok) { Write-Host "Installed. Start 'Ed Explorer' from the Start menu." ; exit 0 }
Write-Host "Installed, but the health check found problems (above)."
exit 1
