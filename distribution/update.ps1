# Brings an installed Digital Mind up to date, and has its exchange go by itself. For Windows. Run it again whenever you like.
#
#   irm https://github.com/gellsmore-svg/Noah/releases/latest/download/update.ps1 | iex
#
# It downloads the latest release, compares it with its checksum, and upgrades. The manager saves every mind first, and goes back by
# itself if something fails. Then it turns on what goes by itself for the mind that has an exchange folder, answers what that mind
# took in before, starts it, and has it start at sign-in. Minds, memories and folders stay as they are, and settings that were
# made before are kept.
#
# These can be set before it is run, as in $env:DIGITAL_MIND_NAME = 'work'
#   DIGITAL_MIND_NAME      the mind, if more than one has an exchange folder. Without it, 'personal' if that one has
#   DIGITAL_MIND_FALLBACK  'none' to use Claude Code only. Without it, Codex steps in when Claude Code cannot be used
#   DIGITAL_MIND_ROOT, ABIGAIL_HOME   where the software and the minds are, if not in the usual places

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # the progress bar makes downloads many times slower in Windows PowerShell
    # What a new trial may use. Kept only when nothing was set before. 'abigail exchange automatic' shows and changes it.
    $limits = @('--sessions-a-day', '6', '--tokens-a-day', '1000000', '--minutes', '15', '--attempts', '2')
    $from = if ($env:DIGITAL_MIND_FROM) { $env:DIGITAL_MIND_FROM } else { 'https://github.com/gellsmore-svg/Noah/releases' }
    $root = if ($env:DIGITAL_MIND_ROOT) { $env:DIGITAL_MIND_ROOT } else { Join-Path $env:LOCALAPPDATA 'DigitalMind' }
    $work = $null
    $encoding = [Console]::OutputEncoding

    function Invoke-Mind([string]$Tool, [string[]]$Words, [switch]$MayFail) {
        # What a program says about an error is not an error of PowerShell
        $ErrorActionPreference = 'Continue'
        $said = & (Join-Path $root "bin\$Tool.cmd") @Words | Out-String
        if ($LASTEXITCODE -ne 0 -and -not $MayFail) { throw "'$Tool $($Words -join ' ')' did not succeed. $said".Trim() }
        $said.Trim()
    }

    try {
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        if (-not (Test-Path (Join-Path $root 'bin\digital-mind.cmd'))) {
            throw "No Digital Mind is installed in $root. Install it first: $from/latest"
        }

        # 1. The software
        $now = Invoke-Mind 'digital-mind' @('status', '--json') -MayFail | ConvertFrom-Json
        if ("$($now.problems)" -match 'digital-mind recover') {
            Write-Host 'An earlier change was interrupted. Finishing or undoing it.'
            Write-Host (Invoke-Mind 'digital-mind' @('recover'))
            $now = Invoke-Mind 'digital-mind' @('status', '--json') -MayFail | ConvertFrom-Json
        }
        $work = Join-Path ([IO.Path]::GetTempPath()) ('digital-mind-update-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
        New-Item -ItemType Directory -Path $work | Out-Null
        $sums = Join-Path $work 'SHA256SUMS'
        Invoke-WebRequest -UseBasicParsing -Uri "$from/latest/download/SHA256SUMS" -OutFile $sums
        if ((Get-Content $sums -Raw) -notmatch '(?m)^([0-9a-f]{64})\s+\*?(digital-mind-(\d+\.\d+\.\d+)-windows-x64\.zip)\s*$') {
            throw 'The latest release names no package for Windows. Nothing was changed.'
        }
        $expected, $name, $latest = $Matches[1], $Matches[2], $Matches[3]
        if ([version]$now.version -lt [version]$latest) {
            Write-Host "Digital Mind $($now.version) is installed. Downloading $latest."
            $package = Join-Path $work $name
            Invoke-WebRequest -UseBasicParsing -Uri "$from/download/digital-mind-$latest/$name" -OutFile $package
            if ((Get-FileHash -Algorithm SHA256 -Path $package).Hash -ne $expected) {
                throw 'The download does not match its checksum. Nothing was changed. Try again, and if it stays so, do not use it.'
            }
            Write-Host 'The download matches its checksum.'
            $words = @('upgrade', $package)
            if ($env:DIGITAL_MIND_NO_PATH) { $words += '--no-path' }
            Write-Host (Invoke-Mind 'digital-mind' $words)
        } else {
            Write-Host "Digital Mind $($now.version) is installed, and is the latest."
        }

        # 2. The mind that has an exchange folder
        $having = @(foreach ($mind in @(Invoke-Mind 'abigail' @('minds', '--json') | ConvertFrom-Json | ForEach-Object { $_ })) {
            if (@((Invoke-Mind 'abigail' @('--mind', $mind.name, 'exchange', 'status', '--json') | ConvertFrom-Json).exchanges).Count) { $mind.name }
        })
        $mind = if ($env:DIGITAL_MIND_NAME) { $env:DIGITAL_MIND_NAME } elseif ($having -contains 'personal') { 'personal' } elseif ($having.Count -eq 1) { $having[0] }
        if (-not $mind -or $having -notcontains $mind) {
            throw "The software is up to date. No exchange was turned on: $(if ($having.Count -gt 1) { "these minds have a folder: $($having -join ', '). Choose one with `$env:DIGITAL_MIND_NAME = 'NAME', and run this again" } else { 'no mind has a folder yet, or not the one that was named' })."
        }
        $exchange = @('--mind', $mind, 'exchange')

        # 3. That it goes by itself
        $set = (Invoke-Mind 'abigail' ($exchange + @('status', '--json')) | ConvertFrom-Json).automatic.settings
        if (-not $set.host) {
            $fallback = if ($env:DIGITAL_MIND_FALLBACK) { $env:DIGITAL_MIND_FALLBACK } else { 'codex' }
            Invoke-Mind 'abigail' ($exchange + @('automatic', 'on', '--host', 'claude', '--fallback', $fallback) + $limits) | Out-Null
            Write-Host "'$mind' now takes conversations in by itself, with Claude Code first."
        } else {
            if (-not $set.on) { Invoke-Mind 'abigail' ($exchange + @('automatic', 'on')) | Out-Null }
            Write-Host "'$mind' keeps the settings that it has."
        }
        try {
            Write-Host (Invoke-Mind 'abigail' ($exchange + @('answer')))
        } catch {
            Write-Host "What was taken in before could not be answered now. Run this again when the folder is there. $_"
        }
        Invoke-Mind 'abigail' ($exchange + @('start')) | Out-Null
        Invoke-Mind 'abigail' ($exchange + @('at-login', 'on')) | Out-Null

        # 4. Whether it works
        Start-Sleep -Seconds 3
        Write-Host ''
        $check = Invoke-Mind 'abigail' ($exchange + @('check')) -MayFail
        Write-Host $check
        if ($check -match '^Ready') {
            Write-Host "`nNothing more is to be done here. If Noah is open, close it and start it again, to have the new version."
        } else {
            Write-Warning 'It is set up, and cannot work yet. Mend what is named above, and run this again.'
        }
    } catch {
        # No 'exit' here: it would close the window that this was typed in
        Write-Host "It stopped: $_" -ForegroundColor Red
    } finally {
        [Console]::OutputEncoding = $encoding
        if ($work -and (Test-Path $work)) { Remove-Item -Recurse -Force -Path $work }
    }
}
