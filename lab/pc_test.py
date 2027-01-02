"""Lab (temporary): the program for the computer, on a real Windows with its antivirus on. YouTube is played by a small server here; GitHub is the real one (a draft release that goes away at the end)."""
import http.server, io, json, os, re, subprocess, sys, threading, time, urllib.request, zipfile
from pathlib import Path
REPO, KEY, ROOT, MEDIA = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent / "media"
HOME, LOCAL = Path(os.environ["USERPROFILE"]), Path(os.environ["LOCALAPPDATA"]) / "AstraPC"
WANT, MARK, ASKED, SAID, END, failed = ["AAAAAAAAAA1", "AAAAAAAAAA2", "AAAAAAAAAA3"], [""], [], [], [True], 0
def api(method, path, body=None, raw=False):
    url = path if path.startswith("http") else f"https://api.github.com/repos/{REPO}{path}"
    r = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Authorization": f"Bearer {KEY}", "Accept": "application/octet-stream" if raw else "application/vnd.github+json", "User-Agent": "lab"})
    with urllib.request.urlopen(r, timeout=60) as x: data = x.read()
    return data if raw else json.loads(data) if data else None
for r in api("GET", "/releases?per_page=100"):
    if r["draft"] and r["tag_name"] == "youtube-test": api("DELETE", f"/releases/{r['id']}"); print("a draft of an earlier test is gone")
box = api("POST", "/releases", {"tag_name": "youtube-test", "name": "test", "draft": True})["id"]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def do_HEAD(s): s.do_GET(True)
    def do_GET(s, head=False):
        p = s.path.split("?")[0].lstrip("/"); ASKED.append(p); code, kind, data = 200, "text/plain; charset=utf-8", b""
        if p == "docs/data/youtube.json": data = json.dumps({"release": box, "wanted": [{"id": i, "title": f"Vidéo « {i} » : Fulgrim & l'épée", "by": "x"} for i in WANT]}, ensure_ascii=False).encode()
        elif p.startswith("pc/"):
            data = (ROOT / p).read_bytes() + (MARK[0].encode() if p.endswith("astra.ps1") else b"")
            if END[0]: data = data.replace(b"[string]$r.Headers['github-authentication-token-expiration']", b"'2027-01-10 09:15:33 UTC'")
        elif p == "AAAAAAAAAA2.mpd": code = 302
        elif (MEDIA / p).is_file(): kind, data = {".mpd": "application/dash+xml", ".mp4": "video/mp4"}.get(Path(p).suffix, "video/iso.segment"), (MEDIA / p).read_bytes()
        elif p == "BBBBBBBBBB4.mpd": kind, data = "application/dash+xml", (MEDIA / "AAAAAAAAAA1.mpd").read_bytes()
        else: code, data = 404, b"no"
        s.send_response(code); s.send_header("Content-Type", kind); s.send_header("Content-Length", str(len(data)))
        if code == 302: s.send_header("Location", "/AAAAAAAAAA2.mp4")
        s.end_headers()
        if not head: s.wfile.write(data)
class Quiet(http.server.ThreadingHTTPServer):
    def handle_error(s, *a): pass
srv = Quiet(("127.0.0.1", 8200), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def check(what, good, more=""):
    global failed; failed += not good; print("PASS" if good else "FAIL", what, "" if good else more, flush=True)
def ps(command, seconds=300):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, timeout=seconds); return (r.stdout + r.stderr).decode("utf-8", "replace")
env = {k: v for k, v in os.environ.items() if k.upper() not in ("GITHUB_TOKEN", "GH_TOKEN", "PSMODULEPATH")} | {"ASTRA_RAW": "http://127.0.0.1:8200", "ASTRA_WATCH": "http://127.0.0.1:8200/{0}.mpd"}
LINE, CLIP = "http://127.0.0.1:8200/pc/installer.ps1", []
def files(): return {a["name"]: a for a in api("GET", f"/releases/{box}/assets?per_page=100") if a["state"] == "uploaded"}
def pcjson(): f = files(); return json.loads(api("GET", f["pc.json"]["url"], raw=True).decode("utf-8-sig")) if "pc.json" in f else {}
def text(log): b = log.read_bytes(); return b.decode("utf-8", "replace") if b"\xc3" in b else b.decode("cp437", "replace")
def paste(shell, seconds=240, refuse=True, enters=0):
    """The line, as you will paste it. What the computer says to the robot on the way is kept in SAID. `refuse`: nobody signs in, GitHub's tool is closed a few seconds after it has given its code."""
    t, log, codes, asked, pressed = time.time(), ROOT / "lab" / "window.txt", [], None, 0; SAID.clear()
    with open(log, "wb") as f:
        p = subprocess.Popen([shell, "-NoProfile", "-Command", f"irm {LINE} | iex"], env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.PIPE)
        while p.poll() is None and time.time() - t < seconds:
            time.sleep(1)
            try:
                x = pcjson().get("say")
                if x and (not SAID or SAID[-1] != x): SAID.append(x)
            except Exception: pass
            seen = re.findall(r"copi[^)]*\)\s*:\s*([0-9A-Z]{4}-[0-9A-Z]{4})", text(log))
            if len(seen) > len(codes):
                codes[:] = seen; asked = asked or round(time.time() - t); time.sleep(2); CLIP[:] = [ps("Get-Clipboard").strip(), ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'login/device' } | ForEach-Object { $_.Name }").split()]
                if refuse: subprocess.run(["taskkill", "/F", "/IM", "gh.exe"], capture_output=True)
            n = text(log).count("pour recommencer")
            if n > pressed:
                pressed = n
                if n <= enters: p.stdin.write(b"\n"); p.stdin.flush()
                else: p.stdin.close()
        code = p.poll()
        if code is None: code = "timeout"; print(ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'powershell|pwsh|yt-dlp|deno|gh|conhost' } | ForEach-Object { '{0} {1} {2}' -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }")); subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    out = text(log); print(f"----- {shell}: {code}, {time.time() - t:.0f} s, GitHub's page after {asked} s, codes {len(codes)}, said {SAID}\n{re.sub(chr(10) + '{2,}', chr(10), out.replace(chr(13), ''))}\n-----", flush=True); return code, out, asked, codes
def loops(): return [l for l in ps("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | Where-Object { $_.CommandLine -match 'AstraPC\\\\astra\\.ps1' } | ForEach-Object { $_.ProcessId }").split() if l.isdigit()]
def stop():
    for p in loops(): subprocess.run(["taskkill", "/T", "/F", "/PID", p], capture_output=True)
def journal(): return (LOCAL / "journal.txt").read_text("utf-8-sig") if (LOCAL / "journal.txt").exists() else ""
try:
    # the antivirus of Windows, as on a computer at home
    print(ps("Set-MpPreference -DisableRealtimeMonitoring $false -DisableScriptScanning $false -DisableBehaviorMonitoring $false -DisableIOAVProtection $false -MAPSReporting Advanced -SubmitSamplesConsent SendSafeSamples; Start-Sleep 5; try { Update-MpSignature } catch { $_.Exception.Message }; for ($i = 0; $i -lt 20 -and -not (Get-MpComputerStatus).RealTimeProtectionEnabled; $i++) { Start-Service WinDefend -ErrorAction SilentlyContinue; Start-Sleep 3; Set-MpPreference -DisableRealtimeMonitoring $false -ErrorAction SilentlyContinue }; Get-MpComputerStatus | Select-Object AMRunningMode, AntivirusEnabled, RealTimeProtectionEnabled, BehaviorMonitorEnabled, IoavProtectionEnabled, AntivirusSignatureVersion | Format-List"))
    control = ps("iex \"'AMSI Test Sample: 7e72c3ce-861b-4339-8740-0ac1484c1386'\""); check("(the antivirus reads what is pasted: its own test line is refused)", "malicious" in control, control[:300])
    old = HOME / "Downloads" / "repost-bot-main (2)" / "repost-bot-main"; old.mkdir(parents=True, exist_ok=True); (old / "local_secrets.env").write_text(f"IG_USER_ID=1\nGITHUB_TOKEN = {KEY}\n")
    time.sleep(1); bad = HOME / "Downloads" / "autre"; bad.mkdir(parents=True, exist_ok=True); (bad / "local_secrets.env").write_text("GITHUB_TOKEN=github_pat_wrong_wrong_wrong_wrong\n")
    code, out, asked, codes = paste("powershell"); have = files(); pc = pcjson(); print(json.dumps(pc, ensure_ascii=False)[:1500])
    check("one line is enough: installed, to the end", code == 0 and "4/4" in out and "C'est fini" in out, code)
    check("the key is never shown nor kept readable", not any(KEY in x for x in (out, json.dumps(pc))) and not any(KEY.encode() in f.read_bytes() for f in LOCAL.rglob("*") if f.is_file() and f.stat().st_size < 1e6))
    check("two videos given, the third is not there", {"AAAAAAAAAA1.zip", "AAAAAAAAAA2.zip", "pc.json"} == set(have), list(have))
    check("a sign of life first, then the work", SAID[:1] == ["start"] and SAID[-1] == "ok", SAID)
    check("it says where it stands, until when its key works, and why a video did not pass", pc["given"] == 2 and pc["say"] == "ok" and pc["version"] == 2 and pc["no"] == {} and pc["until"] == "2027-01-10" and "404" in pc["why"] and any("relié" in l for l in pc["log"]) and pc["windows"].startswith("10."), pc)
    check("a key that has an end: the offer comes after the end, and refusing it is no harm", asked and "finit le 10/01" in out and out.index("C'est fini") < out.index("Encore mieux") < out.find("Pas grave"), asked)
    one, two = (zipfile.ZipFile(io.BytesIO(api("GET", have[f"AAAAAAAAAA{n}.zip"]["url"], raw=True))) for n in (1, 2))
    info = json.loads(one.read("info.json").decode("utf-8-sig")); check("pictures and sound apart, with what the page says; a video in one piece", sorted(one.namelist()) == ["info.json", "sound.m4a", "video.mp4"] and info["id"] == "AAAAAAAAAA1" and info["title"] and sorted(two.namelist()) == ["info.json", "video.mp4"], (one.namelist(), two.namelist(), info))
    link = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Astra.lnk"; check("it starts with Windows", link.exists()); time.sleep(3); check("it goes on without a window", len(loops()) == 1, loops())
    print(journal()); check("the journal has its accents", "Vidéo « AAAAAAAAAA1 »" in journal(), journal())
    print(ps("function Invoke-WebRequest { $h = New-Object 'Collections.Generic.Dictionary[string,string]' ([StringComparer]::OrdinalIgnoreCase); $h['GitHub-Authentication-Token-Expiration'] = '2027-02-03 09:15:33 UTC'; [pscustomobject]@{ Headers = $h } }; $env:ASTRA_RAW = 'http://127.0.0.1:8200'; (Get-Content \"$env:LOCALAPPDATA\\AstraPC\\astra.ps1\" -Raw -Encoding UTF8).Replace(\"'2027-01-10 09:15:33 UTC'\", '[string]$r.Headers[\"github-authentication-token-expiration\"]') | Set-Content \"$env:LOCALAPPDATA\\AstraPC\\essai.ps1\" -Encoding UTF8; & \"$env:LOCALAPPDATA\\AstraPC\\essai.ps1\" -Tell ok")); check("the end of a key is read where GitHub writes it", pcjson()["until"] == "2027-02-03", pcjson()); (LOCAL / "essai.ps1").unlink()
    # Windows starts again, with a new version of the program and one more video
    END[0] = False; stop(); MARK[0] = "\n# version 3\n"; WANT.append("BBBBBBBBBB4"); subprocess.Popen(["cmd", "/c", "start", "", str(link)], env=env)
    for _ in range(45):
        time.sleep(2)
        if "BBBBBBBBBB4.zip" in files(): break
    check("after a restart: the new version, then the new video", "BBBBBBBBBB4.zip" in files() and "# version 3" in (LOCAL / "astra.ps1").read_text("utf-8-sig") and len(loops()) == 1, (list(files()), loops(), journal()))
    # pasted again, in the other PowerShell, while it is running, without any key in the folders: it has its own
    (old / "local_secrets.env").unlink(); (bad / "local_secrets.env").unlink(); code, out, asked, codes = paste("pwsh"); time.sleep(3); pc = pcjson()
    check("pasted a second time: no harm, and no sign-in", code == 0 and not codes and "Ça bloque" not in out and "C'est fini" in out and len(loops()) == 1, (code, loops()))
    check("a video that YouTube never gives is reported", "AAAAAAAAAA3" in pc["no"] and pc["given"] == 3, pc); check("asked for once more, not again and again", 3 <= ASKED.count("AAAAAAAAAA3.mpd") <= 14, ASKED.count("AAAAAAAAAA3.mpd"))
    # none of the first videos passes
    WANT[:] = ["CCCCCCCCCC5", "CCCCCCCCCC6"]; code, out, asked, codes = paste("powershell"); pc = pcjson(); check("none of the first videos passes: in place all the same, the robot knows why, and it goes on trying", code == 0 and "Tout est en place, mais" in out and "404" in pc["why"] and len(loops()) == 1, (code, pc, loops()))
    # a tool is not there any more: the robot knows
    def away(f):
        for _ in range(20):
            try: f.unlink(missing_ok=True); return
            except PermissionError: time.sleep(1)
        raise SystemExit(f"{f} cannot be deleted")
    stop(); away(LOCAL / "yt-dlp.exe"); WANT[:] = ["CCCCCCCCCC7"]; r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(LOCAL / "astra.ps1"), "-Once", "-Talk"], env=env, capture_output=True, stdin=subprocess.DEVNULL); pc = pcjson(); print(r.stdout.decode("cp437", "replace")[-400:]); check("a trouble on the way: told to the robot", r.returncode == 1 and pc["say"] == "trouble" and pc["why"], (r.returncode, pc))
    # the tools cannot be put in place: the robot knows, no picture is needed
    (LOCAL / "yt-dlp.exe" / "x").mkdir(parents=True); code, out, asked, codes = paste("powershell"); pc = pcjson(); check("something stops the installation: said in the window, and to the robot", code != 0 and "Ça bloque ici : 2/4 Les outils" in out and "pas besoin de photo" in out and pc["say"] == "blocked" and pc["why"].startswith("2/4 Les outils : "), (code, pc)); (LOCAL / "yt-dlp.exe" / "x").rmdir(); (LOCAL / "yt-dlp.exe").rmdir()
    # no key: GitHub's own sign-in, at once
    stop(); [away(f) for f in (LOCAL / "acces.bin", LOCAL / "gh.exe")]; code, out, asked, codes = paste("powershell", enters=1)
    check("without a key: GitHub's own sign-in comes first, within a minute; its page opens, the code is copied", asked and asked < 60 and "2/4" not in out and CLIP and CLIP[0] == codes[-1] and CLIP[1], (asked, codes, CLIP, out[-600:])); check("not used: Enter gives another code; then it says what stops it", len(set(codes)) == 2 and "Ça bloque ici : 1/4" in out and "Envoie une photo" in out, codes)
    # somebody signs in (a small program plays GitHub's tool, an older one that does not know --no-expiring)
    (ROOT / "lab" / "gh.cs").write_text("""using System; using System.IO; using System.Threading;
class P { static int Main(string[] a) { string dir = AppDomain.CurrentDomain.BaseDirectory, mark = Path.Combine(dir, "signed.txt");
  if (a[1] == "login") { if (Array.IndexOf(a, "--no-expiring") >= 0) { Console.Error.WriteLine("unknown flag: --no-expiring"); return 1; }
    Console.Error.WriteLine("! First copy your one-time code: 1A2B-3C4D"); Console.Error.WriteLine("Open this URL to continue in your web browser: https://github.com/login/device"); Thread.Sleep(7000); File.WriteAllText(mark, "yes"); Console.Error.WriteLine("Authentication complete."); return 0; }
  if (!File.Exists(mark)) { Console.Error.WriteLine("no oauth token found for github.com"); return 1; } Console.WriteLine(Environment.GetEnvironmentVariable("LAB_KEY")); return 0; } }""")
    print(subprocess.run([r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/out:" + str(LOCAL / "gh.exe"), str(ROOT / "lab" / "gh.cs")], capture_output=True, text=True).stdout); env["LAB_KEY"] = KEY; END[0] = True; WANT[:] = ["AAAAAAAAAA1", "DDDDDDDDDD8"]
    for n in ("AAAAAAAAAA1.zip",): api("DELETE", files()[n]["url"])
    code, out, asked, codes = paste("powershell", refuse=False); pc = pcjson(); check("signed in: linked, and installed to the end; that key has no end", code == 0 and codes == ["1A2B-3C4D"] and 0 < out.find("1A2B-3C4D") < out.find("2/4") and "C'est fini" in out and "Encore mieux" not in out and pc["until"] == "" and "AAAAAAAAAA1.zip" in files(), (code, codes, pc)); check("...and is not copied anywhere", not any(KEY.encode() in f.read_bytes() for f in LOCAL.rglob("*") if f.is_file() and f.stat().st_size < 1e6) and KEY not in out)
    # a key that has an end, then the sign-in: for good
    stop(); away(LOCAL / "signed.txt"); away(LOCAL / "acces.bin"); (old / "local_secrets.env").write_text(f"GITHUB_TOKEN='{KEY}'\n"); code, out, asked, codes = paste("powershell", refuse=False); pc = pcjson(); check("a key that has an end, then signed in: for good", code == 0 and "finit le 10/01" in out and "pour toujours" in out and pc["until"] == "", (code, pc))
    stop(); (old / "local_secrets.env").unlink(); api("DELETE", files()["AAAAAAAAAA1.zip"]["url"]); subprocess.Popen(["cmd", "/c", "start", "", str(link)], env=env)
    for _ in range(45):
        time.sleep(2)
        if "AAAAAAAAAA1.zip" in files(): break
    check("...the program goes on with it", "AAAAAAAAAA1.zip" in files() and len(loops()) == 1, (list(files()), journal()[-500:]))
    print(ps("Get-MpThreatDetection | Select-Object -First 20 ThreatID, ProcessName, Resources, ActionSuccess | Format-List; Get-MpThreat | Select-Object ThreatName, IsActive, Resources | Format-List")[:3000] or "(the antivirus found nothing)")
    threats = ps("(Get-MpThreatDetection | Where-Object { \"$($_.Resources)\" -match 'AstraPC|8200|installer' } | Measure-Object).Count").strip(); check("the antivirus has nothing against it", threats == "0", threats)
finally:
    api("DELETE", f"/releases/{box}")
print("ALL GOOD" if not failed else f"{failed} FAILED"); sys.exit(bool(failed))
