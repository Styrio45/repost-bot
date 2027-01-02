# To paste in PowerShell, once:
#   irm https://raw.githubusercontent.com/Styrio45/repost-bot/main/pc/installer.ps1 | iex
#
# It puts astra.ps1 on your computer (what it does is written there), with the two tools it needs: yt-dlp and deno,
# from their official pages. It takes the GitHub key that you had made for the old program; without one that works,
# you sign in to GitHub in your browser: that comes first, while you are looking. Then it starts with Windows,
# without a window. If something stops it, it says so to the robot by itself.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $repo, $dir = 'Styrio45/repost-bot', "$env:LOCALAPPDATA\AstraPC"
    $ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $raw = if ($env:ASTRA_RAW) { $env:ASTRA_RAW } else { "https://raw.githubusercontent.com/$repo/main" }
    $step, $linked = 'Le début', $false

    function Get-Text([string]$url) {
        $web = New-Object Net.WebClient
        $web.Encoding = [Text.Encoding]::UTF8
        try { $web.DownloadString($url) } finally { $web.Dispose() }
    }
    function Get-File([string]$url, [string]$to) { Invoke-WebRequest $url -OutFile $to -UseBasicParsing }
    function Get-Program([string]$url, [string]$name) {                            # one program out of a ZIP
        Get-File $url "$dir\neuf.zip"
        Remove-Item "$dir\neuf" -Recurse -Force -ErrorAction SilentlyContinue
        [IO.Compression.ZipFile]::ExtractToDirectory("$dir\neuf.zip", "$dir\neuf")
        Move-Item (Get-ChildItem "$dir\neuf" -Filter $name -Recurse | Select-Object -First 1).FullName "$dir\$name" -Force
        Remove-Item "$dir\neuf", "$dir\neuf.zip" -Recurse -Force
    }
    function Invoke-Astra([string]$key, [string[]]$what) {                         # true: all went well
        $env:ASTRA_KEY = $key
        & $ps -NoProfile -ExecutionPolicy Bypass -File "$dir\astra.ps1" @what | Out-Host
        $env:ASTRA_KEY = ''
        $LASTEXITCODE -eq 0
    }
    function Find-Keys {
        $places = @("$env:USERPROFILE\Downloads", "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Documents", "$env:USERPROFILE\OneDrive",
                    [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('MyDocuments')) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
        $files = foreach ($p in $places) { Get-ChildItem $p -Filter local_secrets.env -Recurse -Depth 4 -File -ErrorAction SilentlyContinue }
        $keys = foreach ($f in $files | Sort-Object LastWriteTime -Descending) {
            foreach ($line in Get-Content $f.FullName) { if ($line -match '^\s*GITHUB_TOKEN\s*=\s*["'']?([\w.-]{20,})') { $Matches[1] } }
        }
        $keys | Select-Object -Unique
    }
    function Request-Key {                                                         # GitHub's own sign-in, in your browser
        if (-not (Test-Path "$dir\gh.exe")) {
            $name = (Invoke-RestMethod 'https://api.github.com/repos/cli/cli/releases/latest' -UserAgent AstraPC).assets | Where-Object { $_.name -like '*_windows_amd64.zip' } | Select-Object -First 1
            Get-Program $name.browser_download_url 'gh.exe'
        }
        Write-Host '      1. Appuie sur Entrée : la page de GitHub s''ouvre.' -ForegroundColor Yellow
        Write-Host '      2. Colle le code avec Ctrl+V (il est déjà copié), puis clique sur les boutons verts.' -ForegroundColor Yellow
        try { [Console]::Beep() } catch { }
        & "$dir\gh.exe" auth login --hostname github.com --git-protocol https --skip-ssh-key --web --clipboard | Out-Host
        ([string](& "$dir\gh.exe" auth token)).Trim()
    }

    Write-Host ''
    Write-Host '  Astra s''installe. Reste devant l''écran une minute : il te demandera peut-être ton accord.' -ForegroundColor Cyan
    try {
        $step = '1/4 L''accès à ton robot'
        Write-Host "  $step"
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        New-Item -ItemType Directory -Force $dir | Out-Null
        $running = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'powershell.exe' -and $_.CommandLine -match 'AstraPC\\astra\.ps1' -or
                                                                    $_.ExecutablePath -in "$dir\yt-dlp.exe", "$dir\deno.exe" })
        foreach ($p in $running) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }              # (an earlier Astra: this one takes its place)
        if ($running) { Start-Sleep -Seconds 2 }
        [IO.File]::WriteAllText("$dir\astra.ps1", (Get-Text "$raw/pc/astra.ps1"), (New-Object Text.UTF8Encoding $true))
        $linked = (Test-Path "$dir\acces.bin") -and (Invoke-Astra '' '-Tell', 'start')
        if (-not $linked) {
            foreach ($key in Find-Keys) { if (Invoke-Astra $key '-Tell', 'start') { $linked = $true; break } }
        }
        if (-not $linked) {
            Write-Host '      Il faut ton accord sur GitHub, une seule fois :' -ForegroundColor Yellow
            $linked = Invoke-Astra (Request-Key) '-Tell', 'start'
            if (-not $linked) { throw 'GitHub ne donne pas accès à ton robot. Il faut te connecter avec le compte Styrio45.' }
        }
        Write-Host '      C''est bon, la suite se fait toute seule.' -ForegroundColor Green

        $step = '2/4 Les outils'
        Write-Host "  $step"
        Get-File 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe' "$dir\yt-dlp.exe"
        Get-Program 'https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip' 'deno.exe'
        foreach ($tool in 'yt-dlp', 'deno') {
            $version = & "$dir\$tool.exe" --version
            if ($LASTEXITCODE -ne 0 -or -not $version) { throw "Windows ne laisse pas démarrer $tool." }
        }

        $step = '3/4 Le démarrage avec Windows'
        Write-Host "  $step"
        $run = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$dir\astra.ps1`""
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Startup'))\Astra.lnk")
        $link.TargetPath, $link.Arguments, $link.WindowStyle = $ps, $run, 7
        $link.Save()

        $step = '4/4 Les premières vidéos'
        Write-Host "  $step (quelques minutes)"
        $good = Invoke-Astra '' '-Once', '-Talk', '-Most', '3'
        Start-Process $ps -WindowStyle Hidden -ArgumentList $run

        Write-Host ''
        if ($good) {
            Write-Host '  C''est fini. Tu peux fermer cette fenêtre : la suite se fait toute seule, sans rien afficher,' -ForegroundColor Green
            Write-Host '  dès que ton ordinateur est allumé.' -ForegroundColor Green
        } else {
            Write-Host '  Tout est en place, mais ces vidéos ne sont pas passées. Tu peux fermer cette fenêtre : il réessaie' -ForegroundColor Yellow
            Write-Host '  tout seul, et le robot sait déjà pourquoi.' -ForegroundColor Yellow
        }
    } catch {
        $why = "$step : $($_.Exception.Message)"
        Write-Host ''
        Write-Host "  Ça bloque ici : $why" -ForegroundColor Red
        $told = $false
        if ($linked) { try { $told = Invoke-Astra '' '-Tell', 'blocked', '-Why', ($why -replace '"', '''') } catch { } }
        if ($told) { Write-Host '  Le robot le sait déjà. Écris juste « bloqué » à Claude, pas besoin de photo.' -ForegroundColor Red }
        else { Write-Host '  Envoie une photo de cette fenêtre à Claude.' -ForegroundColor Red }
        if ($env:ASTRA_RAW) { throw }
        return
    }

    # a key made by hand can have an end: GitHub's sign-in has none
    try {
        $end = ([IO.File]::ReadAllText("$dir\pc.json") | ConvertFrom-Json).until
        if ($end) {
            Write-Host ''
            Write-Host "  Encore mieux, en 30 secondes : ton accès actuel finit le $($end.Substring(8, 2))/$($end.Substring(5, 2)). Pour qu'il ne finisse jamais :" -ForegroundColor Yellow
            $key = Request-Key
            if (-not $key -or -not (Invoke-Astra $key '-Tell', 'ok') -or ([IO.File]::ReadAllText("$dir\pc.json") | ConvertFrom-Json).until) { throw 'non' }
            Write-Host '  C''est bon, pour toujours. Tu peux fermer cette fenêtre.' -ForegroundColor Green
        }
    } catch { Write-Host '  Pas grave : tout marche jusque-là, et l''application te le redira.' -ForegroundColor Yellow }
}
