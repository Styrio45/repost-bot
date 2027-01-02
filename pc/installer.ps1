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
    function Get-File([string]$url, [string]$to) {
        for ($try = 1; ; $try++) {
            try { Invoke-WebRequest $url -OutFile $to -UseBasicParsing; return } catch { if ($try -ge 3) { throw }; Start-Sleep -Seconds 3 }
        }
    }
    function Get-Program([string]$url, [string]$name) {                            # one program out of a ZIP
        Get-File $url "$dir\neuf.zip"
        Remove-Item "$dir\neuf" -Recurse -Force -ErrorAction SilentlyContinue
        [IO.Compression.ZipFile]::ExtractToDirectory("$dir\neuf.zip", "$dir\neuf")
        Move-Item (Get-ChildItem "$dir\neuf" -Filter $name -Recurse | Select-Object -First 1).FullName "$dir\$name" -Force
        Remove-Item "$dir\neuf", "$dir\neuf.zip" -Recurse -Force
    }
    function Invoke-Astra([string]$key, [string]$what) {                           # true: all went well
        $env:ASTRA_KEY = $key
        $p = Start-Process $ps "-NoProfile -ExecutionPolicy Bypass -File `"$dir\astra.ps1`" $what" -NoNewWindow -Wait -PassThru
        $env:ASTRA_KEY = ''
        $p.ExitCode -eq 0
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
    function Connect-GitHub([string]$say) {                                        # GitHub's own tool and its page, in your browser: it keeps the key
        if (-not (Test-Path "$dir\gh.exe")) {
            $name = (Invoke-RestMethod 'https://api.github.com/repos/cli/cli/releases/latest' -UserAgent AstraPC).assets | Where-Object { $_.name -like '*_windows_amd64.zip' } | Select-Object -First 1
            Get-Program $name.browser_download_url 'gh.exe'
        }
        $page, $said, $lasting = 'https://github.com/login/device', "$dir\github.txt", ' --no-expiring'
        for ($try = 1; $try -le 10; $try++) {
            $p = Start-Process "$dir\gh.exe" "auth login --hostname github.com --git-protocol https --skip-ssh-key --web$lasting" -NoNewWindow -PassThru -RedirectStandardError $said -RedirectStandardOutput "$said.2"
            $code = ''
            for ($i = 0; $i -lt 60 -and -not $code; $i++) {
                Start-Sleep -Milliseconds 500
                $ended, $text = $p.HasExited, [string](Get-Content $said -Raw -ErrorAction SilentlyContinue)
                $code = [regex]::Match($text, '\b[0-9A-Z]{4}-[0-9A-Z]{4}\b').Value
                if ($ended) { break }
            }
            if (-not $code) {
                if ($lasting) { $lasting = ''; continue }                          # (an older tool does not know this word)
                throw "GitHub n'a pas donné de code. $text"
            }
            try { Set-Clipboard $code } catch { }
            try { Start-Process $page } catch { }
            try { [Console]::Beep() } catch { }
            Write-Host '      La page de GitHub vient de s''ouvrir dans ton navigateur :' -ForegroundColor Yellow
            Write-Host '        1. Si elle montre ton compte, clique sur « Continue ».' -ForegroundColor Yellow
            Write-Host '        2. Colle ce code avec Ctrl+V (il est déjà copié) :  ' -ForegroundColor Yellow -NoNewline
            Write-Host $code -ForegroundColor White
            Write-Host '        3. Clique sur « Continue », puis sur « Authorize github ».' -ForegroundColor Yellow
            Write-Host "      S'il demande ton mot de passe, c'est normal. Rien ne s'ouvre ? Va sur $($page.Substring(8))" -ForegroundColor Gray
            while (-not $p.HasExited) { Start-Sleep -Milliseconds 500 }
            $text = [string](Get-Content $said -Raw -ErrorAction SilentlyContinue)
            Remove-Item $said, "$said.2" -Force -ErrorAction SilentlyContinue
            if (Invoke-Astra 'gh' "-Tell $say") { return $true }
            if ($text -match 'Authentication complete|Logged in') { Write-Host '      Ce compte n''a pas accès à ton robot : il faut le compte Styrio45.' -ForegroundColor Red }
            else { Write-Host '      Le code n''a pas servi.' -ForegroundColor Red }
            Write-Host '      Appuie sur Entrée pour recommencer.' -ForegroundColor Yellow
            if ($null -eq (Read-Host)) { break }
        }
        $false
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
        $keys = @(if (Test-Path "$dir\acces.bin") { '' }) + @(if (Test-Path "$dir\gh.exe") { 'gh' }) + @(Find-Keys)
        foreach ($key in $keys) { if (Invoke-Astra $key '-Tell start') { $linked = $true; break } }
        if (-not $linked) {
            Write-Host '      Il faut ton accord sur GitHub, une seule fois. Attends...' -ForegroundColor Yellow
            $linked = Connect-GitHub 'start'
            if (-not $linked) { throw 'GitHub n''a pas donné accès à ton robot.' }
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
        $good = Invoke-Astra '' '-Once -Talk -Most 3'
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
        if ($linked) { try { $told = Invoke-Astra '' "-Tell blocked -Why `"$(($why -replace '["\r\n]+', ' ').TrimEnd('\', ' '))`"" } catch { } }
        if ($told) { Write-Host '  Le robot le sait déjà. Écris juste « bloqué » à Claude, pas besoin de photo.' -ForegroundColor Red }
        else { Write-Host '  Envoie une photo de cette fenêtre à Claude.' -ForegroundColor Red }
        if ($env:ASTRA_RAW) { throw }
        return
    }

    # a key made by hand can have an end: with GitHub's sign-in, it has none
    try {
        $end = ([IO.File]::ReadAllText("$dir\pc.json") | ConvertFrom-Json).until
        if ($end) {
            Write-Host ''
            Write-Host "  Encore mieux, en 30 secondes : ton accès actuel finit le $($end.Substring(8, 2))/$($end.Substring(5, 2)). Pour qu'il ne finisse jamais :" -ForegroundColor Yellow
            if (-not (Connect-GitHub 'ok')) { throw 'non' }
            Write-Host '  C''est bon, pour toujours. Tu peux fermer cette fenêtre.' -ForegroundColor Green
        }
    } catch { Write-Host '  Pas grave : tout marche jusque-là, et l''application te le redira.' -ForegroundColor Yellow }
}
