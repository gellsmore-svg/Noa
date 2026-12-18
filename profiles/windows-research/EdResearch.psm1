# Shared helpers for Noa's Windows research profile. Composition only: no product function.
# Windows PowerShell 5.1 compatible.

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function Get-Sha256([string]$Path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Get-TreeDigest([string]$Root) {
    # Every file's relative path and SHA-256, in order. Equal trees give equal digests.
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $buffer = New-Object System.IO.MemoryStream
    $base = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\') + '\'
    Get-ChildItem -LiteralPath $Root -Recurse -File | Sort-Object { $_.FullName.Substring($base.Length).Replace('\', '/') } -CaseSensitive | ForEach-Object {
        $relative = $_.FullName.Substring($base.Length).Replace('\', '/')
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($relative + [char]0 + (Get-Sha256 $_.FullName))
        $buffer.Write($bytes, 0, $bytes.Length)
    }
    $buffer.Position = 0
    ($sha.ComputeHash($buffer) | ForEach-Object { $_.ToString('x2') }) -join ''
}

function Read-Json([string]$Path) {
    Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}

function Write-JsonAtomic([string]$Path, $Value) {
    $tmp = "$Path.partial"
    $json = $Value | ConvertTo-Json -Depth 12
    [System.IO.File]::WriteAllText($tmp, $json, (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

function Test-ReleaseFiles([string]$Release) {
    # Refuse a release whose files are not the ones its manifest names.
    $manifest = Read-Json (Join-Path $Release 'release-manifest.json')
    foreach ($entry in $manifest.files.PSObject.Properties) {
        $file = Join-Path $Release $entry.Value.file
        if (-not (Test-Path -LiteralPath $file)) { throw "release file missing: $($entry.Value.file). Download the release again." }
        $found = Get-Sha256 $file
        if ($found -ne $entry.Value.sha256) { throw "release file $($entry.Value.file) does not match its manifest (sha256 $found). Download the release again." }
    }
    $manifest
}

function Install-AppVersion([string]$Release, $Manifest, [string]$Root) {
    # Unpack into app\<version>.partial and rename only when complete, so an interrupted
    # install leaves no half version in use; a leftover .partial is removed on the next run.
    $apps = Join-Path $Root 'app'
    New-Item -ItemType Directory -Force -Path $apps | Out-Null
    Get-ChildItem -LiteralPath $apps -Directory -Filter '*.partial' | Remove-Item -Recurse -Force
    $target = Join-Path $apps $Manifest.version
    if (Test-Path -LiteralPath $target) { return $target }
    $partial = "$target.partial"
    New-Item -ItemType Directory -Force -Path $partial | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    foreach ($role in 'explorer', 'witness') {
        [System.IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $Release $Manifest.files.$role.file), $partial)
    }
    Rename-Item -LiteralPath $partial -NewName (Split-Path $target -Leaf)
    $target
}

function Set-Current([string]$Root, [string]$Version) {
    $link = Join-Path $Root 'app\current'
    if (Test-Path -LiteralPath $link) { cmd /c rmdir "$link" | Out-Null }
    New-Item -ItemType Junction -Path $link -Target (Join-Path $Root "app\$Version") | Out-Null
}

function Invoke-Doctor([string]$Witness, [switch]$Quick) {
    $arguments = @('doctor')
    if ($Quick) { $arguments += '--quick' }
    $output = & $Witness @arguments 2>&1 | Out-String
    $start = $output.IndexOf('{')
    if ($start -lt 0) { throw "ed-witness doctor gave no report: $output" }
    $output.Substring($start) | ConvertFrom-Json
}

function Write-EdConfig([string]$Root, [string]$Corpus) {
    $folder = Join-Path $env:LOCALAPPDATA 'Ed'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    $config = [ordered]@{
        format        = 'ed-config/1'
        corpus        = $Corpus
        lexicon       = (Join-Path $Root 'knowledge\biblical-lexicon')
        english_index = (Join-Path $Root 'indexes\english-wordnet.sqlite')
        workspaces    = (Join-Path $Root 'research\workspaces')
        edition       = 'bsb'
        read_only     = $false
    }
    $examiners = Join-Path $Root 'config\examiners.json'
    if (Test-Path -LiteralPath $examiners) { $config.examiners = $examiners }
    Write-JsonAtomic (Join-Path $folder 'ed-config.json') $config
    Join-Path $folder 'ed-config.json'
}

function New-Shortcut([string]$Root) {
    $programs = [Environment]::GetFolderPath('Programs')
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut((Join-Path $programs 'Ed Explorer.lnk'))
    $link.TargetPath = Join-Path $Root 'app\current\ed-explorer\ed-explorer.exe'
    $link.WorkingDirectory = Join-Path $Root 'research'
    $link.Description = 'Ed: explore Scripture'
    $link.Save()
    Join-Path $programs 'Ed Explorer.lnk'
}

Export-ModuleMember -Function *
