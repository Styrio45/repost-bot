# AstraPC: the part of the bot that lives on your computer (pc/installer.ps1 puts it there, once).
#
# GitHub's servers can search YouTube but not download from it: this does, when your computer is on, without a
# window. It takes the list of the bot (docs/data/youtube.json) and gives it each video, in the release "youtube"
# of the repository, a draft that only you can see: <id>.zip with video.mp4, sound.m4a and info.json. Nothing is
# published from here.
#
# pc.json, in the same box, says where your computer stands: linked, at work, stopped by something, and why.
#
# Everything is in %LOCALAPPDATA%\AstraPC (journal.txt says what was done). To remove it: delete that folder, and
# "Astra" in the Startup folder of Windows (Win+R, shell:startup).
param([switch]$Once, [switch]$Talk, [int]$Most = 40, [string]$Tell, [string]$Why)           # (-Tell: only says where it stands)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem, System.Security

$Repo = 'Styrio45/repost-bot'
$Here = Split-Path -Parent $PSCommandPath
$Raw = if ($env:ASTRA_RAW) { $env:ASTRA_RAW } else { "https://raw.githubusercontent.com/$Repo/main" }        # (ASTRA_*: the tests)
$Watch = if ($env:ASTRA_WATCH) { $env:ASTRA_WATCH } else { 'https://www.youtube.com/watch?v={0}' }
$Pause = if ($env:ASTRA_RAW) { 0 } else { 8 }           # seconds between two videos: YouTube is not hurried
$Version = 2
$Key = $env:ASTRA_KEY              # (from pc/installer.ps1: kept once it has worked)
$env:ASTRA_KEY = ''
$Gone = 'Private video|Video unavailable|has been removed|no longer available|terminated|members.only|confirm your age|in your country|copyright'
$Wait = 'not a bot|HTTP Error 429|rate.limit|try again later'

function Say([string]$text, [switch]$Quiet) {
    Add-Content -Path "$Here\journal.txt" -Value ('{0:dd/MM HH:mm} {1}' -f (Get-Date), $text) -Encoding UTF8
    if ($Talk -and -not $Quiet) { Write-Host "      $text" }
}

function Show([string]$text, [switch]$More) { if ($Talk) { Write-Host $text -NoNewline:$More } }

function Read-Text([string]$url) {
    $web = New-Object Net.WebClient
    $web.Encoding = [Text.Encoding]::UTF8
    try { $web.DownloadString($url) } finally { $web.Dispose() }
}

function Save-Text([string]$path, [string]$text) {
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $true))         # (Windows PowerShell needs the mark at the start)
}

# The GitHub key, closed by Windows: only this account of this computer can open it. "gh": it stays with GitHub's own
# tool, where you signed in, which renews it when it has to.
function Save-Key([string]$key) {
    [IO.File]::WriteAllBytes("$Here\acces.bin", [Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::UTF8.GetBytes($key), $null, 'CurrentUser'))
}

function Get-Kept {
    if ($Key) { return $Key }
    [Text.Encoding]::UTF8.GetString([Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes("$Here\acces.bin"), $null, 'CurrentUser'))
}

function Read-Key {
    $kept = Get-Kept
    if ($kept -ne 'gh') { return $kept }
    $r = Run-Tool "$Here\gh.exe" @('auth', 'token', '--hostname', 'github.com') 2
    if ($r.code -ne 0 -or -not $r.out.Trim()) { throw "GitHub demande de te reconnecter ($($r.err))" }
    $r.out.Trim()
}

function Ask-GitHub([string]$method, [string]$url, [string]$file, [string]$type) {
    $k = @{ Method = $method; Uri = $url; UserAgent = 'AstraPC'; Headers = @{ Authorization = "Bearer $(Read-Key)"; Accept = 'application/vnd.github+json' }; TimeoutSec = 120 }
    if ($file) { $k.InFile = $file; $k.ContentType = $type; $k.TimeoutSec = 3600 }
    Invoke-RestMethod @k
}

function Get-Given([string]$box) {
    $all = @{}
    for ($page = 1; $page -lt 11; $page++) {
        $some = Ask-GitHub Get "https://api.github.com/repos/$Repo/releases/$box/assets?per_page=100&page=$page"
        foreach ($a in $some) { if ($a.name) { $all[$a.name] = $a } }
        if (@($some).Count -lt 100) { break }
    }
    $all
}

function Give([string]$box, [string]$name, [string]$file, [string]$type, $old) {
    if ($old) { Ask-GitHub Delete "https://api.github.com/repos/$Repo/releases/assets/$($old.id)" | Out-Null }
    Ask-GitHub Post "https://uploads.github.com/repos/$Repo/releases/$box/assets?name=$name" $file $type | Out-Null
}

function Run-Tool([string]$exe, [string[]]$list, [int]$minutes) {
    $p = New-Object Diagnostics.Process
    $p.StartInfo.FileName = $exe
    $p.StartInfo.Arguments = ($list | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' '
    $p.StartInfo.WorkingDirectory = $Here
    $p.StartInfo.UseShellExecute = $false
    $p.StartInfo.CreateNoWindow = $true
    $p.StartInfo.RedirectStandardOutput = $true
    $p.StartInfo.RedirectStandardError = $true
    [void]$p.Start()
    $out = $p.StandardOutput.ReadToEndAsync()
    $err = $p.StandardError.ReadToEndAsync()
    if (-not $p.WaitForExit($minutes * 60000)) {
        & taskkill.exe /T /F /PID $p.Id | Out-Null
        return @{ code = 1; err = 'too long' }
    }
    $p.WaitForExit()
    @{ code = $p.ExitCode; out = $out.Result; err = $err.Result }
}

# Where your computer stands, in the same box.
function Tell-Robot([string]$say, [string]$why) {
    $box = [string](Read-Text "$Raw/docs/data/youtube.json" | ConvertFrom-Json).release
    $r = Invoke-WebRequest "https://api.github.com/repos/$Repo/releases/$box" -UseBasicParsing -UserAgent AstraPC -TimeoutSec 120 -Headers @{ Authorization = "Bearer $(Read-Key)" }
    $end = if ((Get-Kept) -eq 'gh') { '' } else { [regex]::Match([string]$r.Headers['github-authentication-token-expiration'], '^\d{4}-\d\d-\d\d').Value }    # (empty: it has no end)
    $s = Read-State
    $log = @(if (Test-Path "$Here\journal.txt") { [IO.File]::ReadAllLines("$Here\journal.txt") | Select-Object -Last 15 })
    $me = [ordered]@{ seen = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss+00:00'); given = $s.given; say = $say; version = $Version; until = $end
                      why = $why; windows = [string][Environment]::OSVersion.Version; no = $s.no; log = $log }
    Save-Text "$Here\pc.json" ($me | ConvertTo-Json -Depth 4)
    Give $box 'pc.json' "$Here\pc.json" 'application/json' (Get-Given $box)['pc.json']
}

# One video in a ZIP: its path, or why there is none.
function Get-Video([string]$id) {
    $dir = "$Here\travail\$id"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $list = @('--ignore-config', '--no-playlist', '--no-progress', '--no-warnings', '--no-part', '--js-runtimes', "deno:$Here\deno.exe", '--max-filesize', '400M',
              '--socket-timeout', '30', '--retries', '3', '-o', "$dir\%(format_id)s.%(ext)s", '--print-to-file',
              '%(.{id,title,description,uploader,uploader_id,channel,duration,license,view_count})j', "$dir\info.txt", ($Watch -f $id))
    # the pictures and the sound apart, as YouTube has them: the bot puts them together
    foreach ($format in '(bv*[vcodec^=avc1]/bv*[ext=mp4]),(ba[ext=m4a]/ba)', 'b[ext=mp4]/b') {
        Get-ChildItem $dir | Remove-Item -Force
        $r = Run-Tool "$Here\yt-dlp.exe" (@('-f', $format) + $list) 20
        if ($r.code -eq 0 -or $r.err -notmatch 'format is not available') { break }
    }
    $files = @(Get-ChildItem $dir -File | Where-Object { $_.Name -ne 'info.txt' } | Sort-Object { $_.Extension -ne '.mp4' })
    if ($r.code -ne 0 -or -not $files) {
        $why = [string]($r.err -split "`n" | Where-Object { $_ -match 'ERROR|too long' } | Select-Object -First 1)
        $why = ($why -replace '^.*?ERROR:\s*(\[[^\]]+\]\s*[\w-]+:\s*)?').Trim()
        return @{ why = $(if ($why) { $why } else { 'no file' }) }
    }
    Save-Text "$dir\info.json" (Get-Content "$dir\info.txt" -Encoding UTF8 -TotalCount 1)
    $zip = "$Here\travail\$id.zip"
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    $z = [IO.Compression.ZipFile]::Open($zip, 'Create')
    try {
        $names = @{ $files[0].FullName = 'video.mp4'; "$dir\info.json" = 'info.json' }
        if ($files.Count -gt 1) { $names[$files[1].FullName] = 'sound.m4a' }
        foreach ($f in $names.Keys) { [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $f, $names[$f], 'NoCompression') }
    } finally { $z.Dispose() }
    @{ zip = $zip }
}

function Read-State {
    $s = @{ no = @{}; fails = @{}; given = 0; updated = ''; until = '' }
    if (Test-Path "$Here\etat.json") {
        $was = Get-Content "$Here\etat.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($k in 'no', 'fails') { foreach ($x in $was.$k.PSObject.Properties) { $s[$k][$x.Name] = $x.Value } }
        foreach ($k in 'given', 'updated', 'until') { if ($was.$k) { $s[$k] = $was.$k } }
    }
    $s
}

# Takes the list, gives the videos: how many, and why the last one that did not pass did not.
function Invoke-Pass {
    $want = Read-Text "$Raw/docs/data/youtube.json" | ConvertFrom-Json
    $box = [string]$want.release
    if (-not $box) { throw 'le robot n''a pas encore ouvert sa boite' }
    $s = Read-State
    $today = Get-Date -Format 'yyyy-MM-dd'
    if ($s.updated -ne $today -and -not $env:ASTRA_RAW) {                          # YouTube changes often, and yt-dlp follows it
        if (Test-Path "$Here\yt-dlp.exe") { [void](Run-Tool "$Here\yt-dlp.exe" @('-U') 5) }
        else { Invoke-WebRequest 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe' -OutFile "$Here\yt-dlp.exe" -UseBasicParsing }
        $s.updated = $today
        Save-Text "$Here\etat.json" ($s | ConvertTo-Json -Depth 4)
    }
    $given = Get-Given $box
    $todo = @($want.wanted | Where-Object { $_.id -match '^[\w-]{11}$' -and $given["$($_.id).zip"].state -ne 'uploaded' -and -not $s.no[$_.id] })
    $note, $done, $why = 'ok', 0, ''
    if ($s.until -and [DateTime]::UtcNow -lt [DateTime]::Parse($s.until).ToUniversalTime()) { $todo, $note = @(), 'pause' }
    foreach ($v in $todo) {
        if ($done -ge $Most) { break }
        Show "      $($v.title)"
        Show '        je la télécharge...' -More
        $got = Get-Video $v.id
        if ($got.zip) {
            Show (' {0:N0} Mo, je la donne au robot...' -f [Math]::Ceiling((Get-Item $got.zip).Length / 1MB)) -More
            Give $box "$($v.id).zip" $got.zip 'application/zip' $given["$($v.id).zip"]             # (an upload that was cut: again)
            $done++
            $s.given++
            $s.fails.Remove($v.id)
            Say "$done. $($v.title)" -Quiet
            Show ' c''est fait.'
        } elseif ($got.why -match $Wait) {
            $note, $s.until, $why = 'pause', [DateTime]::UtcNow.AddHours(3).ToString('o'), $got.why
            Show ''
            Say "YouTube demande une pause ($why)"
        } else {
            $s.fails[$v.id] = 1 + [int]$s.fails[$v.id]
            $why = $got.why.Substring(0, [Math]::Min(200, $got.why.Length))
            if ($why -match $Gone -or $s.fails[$v.id] -ge 3) { $s.no[$v.id] = $why }
            Show ''
            Say "pas possible : $($v.title) ($why)"
        }
        Get-ChildItem "$Here\travail" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Save-Text "$Here\etat.json" ($s | ConvertTo-Json -Depth 4)
        if ($note -eq 'pause') { break }
        Start-Sleep -Seconds $Pause
    }
    Save-Text "$Here\etat.json" ($s | ConvertTo-Json -Depth 4)
    Tell-Robot $note $why
    @{ done = $done; why = $why }
}

# The new version of this file, when there is one: it takes the place of this one.
function Update-Self {
    $new, $errors = (Read-Text "$Raw/pc/astra.ps1"), $null
    [void][Management.Automation.Language.Parser]::ParseInput($new, [ref]$null, [ref]$errors)
    if ($errors.Count -or $new -notmatch '^# AstraPC' -or $new.Trim() -eq [IO.File]::ReadAllText($PSCommandPath).Trim()) { return $false }
    Save-Text $PSCommandPath $new
    $true
}

if ($Tell) {
    try { Tell-Robot $Tell $Why } catch { Say "GitHub ne répond pas oui : $($_.Exception.Message)"; exit 1 }
    Say $(if ($Why) { "bloqué : $Why" } else { 'relié au robot' })
    if ($Key) { Save-Key $Key }
    exit 0
}
if ($Key) { Save-Key $Key }
$alone = New-Object Threading.Mutex($false, 'Local\AstraPC')
try { $free = $alone.WaitOne(0) } catch { $free = $true }                          # (the last one stopped without saying so)
if (-not $free) { exit }
$again = $false
while ($true) {
    $minutes = 60
    try {
        if (-not $Once) { $again = Update-Self }
        if ($again) { break }
        $pass = Invoke-Pass
        if ($Once -and $pass.why -and -not $pass.done) { exit 2 }                   # (the robot knows why)
    } catch {
        $trouble = $_.Exception.Message
        Show ''
        Say "souci : $trouble"
        try { Tell-Robot 'trouble' $trouble } catch { }                            # (without the Internet it tells nobody)
        if ($Once) { exit 1 }
        $minutes = 15
    }
    if ($Once) { break }
    if ((Get-Item "$Here\journal.txt" -ErrorAction SilentlyContinue).Length -gt 300KB) { Set-Content "$Here\journal.txt" (Get-Content "$Here\journal.txt" -Tail 300 -Encoding UTF8) -Encoding UTF8 }
    Start-Sleep -Seconds (60 * $minutes)
}
$alone.ReleaseMutex()
if ($again) { Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`"" }
