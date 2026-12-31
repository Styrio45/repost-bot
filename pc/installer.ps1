# To paste in PowerShell, once:
#   irm https://raw.githubusercontent.com/Styrio45/repost-bot/main/pc/installer.ps1 | iex
#
# It puts astra.ps1 on your computer (what it does is written there), with the two tools it needs: yt-dlp and deno,
# from their official pages. It takes the GitHub key that you had made for the old program; without one, you sign in
# to GitHub in your browser. Then it starts with Windows, without a window.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $repo, $dir = 'Styrio45/repost-bot', "$env:LOCALAPPDATA\AstraPC"
    $ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $raw = if ($env:ASTRA_RAW) { $env:ASTRA_RAW } else { "https://raw.githubusercontent.com/$repo/main" }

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
    function Test-Key([string]$key, [string]$box) {                                # a draft: only somebody who may write in the repository sees it
        try { [string](Invoke-RestMethod "https://api.github.com/repos/$repo/releases/$box" -UserAgent AstraPC -Headers @{ Authorization = "Bearer $key" }).id -eq $box } catch { $false }
    }
    function Find-Key([string]$box) {
        $places = @("$env:USERPROFILE\Downloads", "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Documents", "$env:USERPROFILE\OneDrive",
                    [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('MyDocuments')) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
        foreach ($p in $places) {
            foreach ($f in Get-ChildItem $p -Filter local_secrets.env -Recurse -Depth 4 -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending) {
                foreach ($line in Get-Content $f.FullName) {
                    if ($line -match '^\s*GITHUB_TOKEN\s*=\s*(\S+)' -and (Test-Key $Matches[1] $box)) { return $Matches[1] }
                }
            }
        }
    }
    function Request-Key {
        Write-Host '      Je ne trouve pas ta clé GitHub : connecte-toi une fois.' -ForegroundColor Yellow
        Write-Host '      Appuie sur Entrée : la page de GitHub s''ouvre. Colle le code (il est déjà copié), puis clique sur le bouton vert.' -ForegroundColor Yellow
        $name = (Invoke-RestMethod 'https://api.github.com/repos/cli/cli/releases/latest' -UserAgent AstraPC).assets | Where-Object { $_.name -like '*_windows_amd64.zip' } | Select-Object -First 1
        Get-Program $name.browser_download_url 'gh.exe'
        & "$dir\gh.exe" auth login --hostname github.com --git-protocol https --skip-ssh-key --web --clipboard | Out-Host
        ([string](& "$dir\gh.exe" auth token)).Trim()
    }

    Write-Host ''
    Write-Host '  Astra s''installe : 2 minutes, tu n''as rien à faire.' -ForegroundColor Cyan
    try {
        Write-Host '  1/4 Les outils'
        New-Item -ItemType Directory -Force $dir | Out-Null
        Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'AstraPC\\astra\.ps1' } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force }                 # (an earlier Astra: this one takes its place)
        Get-File 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe' "$dir\yt-dlp.exe"
        Get-Program 'https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip' 'deno.exe'
        $version = & "$dir\yt-dlp.exe" --version
        if ($LASTEXITCODE -ne 0 -or -not $version) { throw 'Windows ne laisse pas démarrer yt-dlp.' }
        [IO.File]::WriteAllText("$dir\astra.ps1", (Get-Text "$raw/pc/astra.ps1"), (New-Object Text.UTF8Encoding $true))

        Write-Host '  2/4 L''accès à ton robot'
        $box = [string](Get-Text "$raw/docs/data/youtube.json" | ConvertFrom-Json).release
        $key = Find-Key $box
        if (-not $key) { $key = Request-Key }
        if (-not (Test-Key $key $box)) { throw 'GitHub ne donne pas accès à ton robot avec ce compte : il faut le compte Styrio45.' }

        Write-Host '  3/4 Le démarrage avec Windows'
        $run = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$dir\astra.ps1`""
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Startup'))\Astra.lnk")
        $link.TargetPath, $link.Arguments, $link.WindowStyle = $ps, $run, 7
        $link.Save()

        Write-Host '  4/4 Les premières vidéos'
        $env:ASTRA_KEY = $key
        & $ps -NoProfile -ExecutionPolicy Bypass -File "$dir\astra.ps1" -Once -Talk -Most 3
        $env:ASTRA_KEY = ''
        if ($LASTEXITCODE -ne 0) { throw 'La première vidéo n''est pas passée.' }
        Start-Process $ps -WindowStyle Hidden -ArgumentList $run

        Write-Host ''
        Write-Host '  C''est fini. Tu peux fermer cette fenêtre : la suite se fait toute seule, sans rien afficher,' -ForegroundColor Green
        Write-Host '  dès que ton ordinateur est allumé.' -ForegroundColor Green
    } catch {
        Write-Host ''
        Write-Host "  Ça bloque ici : $($_.Exception.Message)" -ForegroundColor Red
        Write-Host '  Envoie une capture de cette fenêtre à Claude.' -ForegroundColor Red
        if ($env:ASTRA_RAW) { throw }
    }
}
