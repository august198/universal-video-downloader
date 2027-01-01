#!/usr/bin/env python3
"""Universal Video Downloader for Termux. Authorized media only."""
import concurrent.futures as cf
import datetime as dt
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

VERSION = "1.3.2"
REPO = "https://raw.githubusercontent.com/august198/universal-video-downloader/main"
HOME = Path.home()
BASE = HOME / ".fb_downloader"
DEST = HOME / "storage/downloads/Facebook_Reels"
HISTORY = BASE / "history.txt"
CONFIG = BASE / "settings.conf"
MODES = {
    "best": ("BEST", "bv*+ba/b"),
    "hd": ("HD", "bv*[height<=1080]+ba/b[height<=1080]"),
    "sd": ("SD", "bv*[height<=480]+ba/b[height<=480]"),
    "mp3": ("MP3", "bestaudio/best"),
}
DEFAULTS = {"AUTO_OPEN": "1", "NOTIFY": "1", "DEFAULT_MODE": "best"}
ENGINE = [sys.executable, "-m", "yt_dlp"]
RETRY = ["--ignore-config", "--no-playlist", "--socket-timeout", "30",
         "--retries", "10", "--fragment-retries", "10",
         "--extractor-retries", "10", "--file-access-retries", "5",
         "--retry-sleep", "3"]

if shutil.which("node"):
    RETRY += ["--js-runtimes", "node"]

def url_from(text):
    for url in re.findall(r"https?://[^\s<>]+", text):
        url = url.rstrip(".,;!)]}")
        try:
            p = urlsplit(url)
            host = (p.hostname or "").lower()
            if not p.username and not p.password and any(
                host == d or host.endswith("." + d)
                for d in ("facebook.com", "fb.watch", "youtube.com", "youtu.be", "tiktok.com")):
                return url
        except ValueError:
            pass
    return None

def setup():
    BASE.mkdir(parents=True, exist_ok=True)
    if not (HOME / "storage/downloads").is_dir():
        raise RuntimeError("Run termux-setup-storage and allow storage permission.")
    DEST.mkdir(parents=True, exist_ok=True)
    HISTORY.touch(exist_ok=True)

def config():
    c = DEFAULTS.copy()
    if CONFIG.exists():
        for line in CONFIG.read_text().splitlines():
            k, sep, v = line.partition("=")
            if sep and k in c:
                c[k] = v
    for k in ("AUTO_OPEN", "NOTIFY"):
        if c[k] not in ("0", "1"):
            c[k] = DEFAULTS[k]
    if c["DEFAULT_MODE"] not in MODES:
        c["DEFAULT_MODE"] = "best"
    return c

def save(c):
    with tempfile.NamedTemporaryFile(mode="w", dir=BASE, delete=False) as f:
        f.write("".join(f"{k}={v}\n" for k,v in c.items()))
        name = f.name
    os.replace(name, CONFIG)

def history(status, mode, value):
    with HISTORY.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} | {status} | {mode} | {value}\n")
        f.flush()

def optional(args):
    try:
        return subprocess.run(args, timeout=10, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False

def notify(c, text):
    if c["NOTIFY"] == "1":
        optional(["termux-notification", "--title", f"Downloader v{VERSION}", "--content", text])

def cmd(mode, folder, result, url, identity):
    opts = (["-x", "--audio-format", "mp3", "--audio-quality", "0"]
            if mode == "mp3" else ["--merge-output-format", "mp4", "--remux-video", "mp4"])
    return ENGINE + RETRY + ["--newline", "--progress", "--continue", "--no-overwrites",
        "--progress-template", f"download:[{identity}] %(progress._percent_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s",
        "-f", MODES[mode][1], *opts, "-P", str(folder),
        "-o", "%(extractor_key)s_%(id)s.%(ext)s",
        "--print-to-file", "after_move:filepath", str(result), "--", url]

def download(raw, mode, c, batch=False):
    url = url_from(raw)
    def finish(status, value):
        history(status, mode, value)
        print(f"{status}: {value}", flush=True)
        if not batch:
            notify(c, f"{status}: {Path(value).name}" if status != "FAILED" else "Download failed")
        if status == "SUCCESS" and not batch and c["AUTO_OPEN"] == "1":
            optional(["termux-open", value])
        return status
    if not url:
        return finish("FAILED", "Invalid or unsupported URL")
    try:
        probe = subprocess.run(ENGINE + RETRY + ["--simulate", "--print",
            "%(extractor_key)s_%(id)s", "--", url], text=True, stdout=subprocess.PIPE)
        ids = probe.stdout.strip().splitlines()
        if probe.returncode or len(ids) != 1 or not re.fullmatch(r"[A-Za-z0-9_.-]{1,180}", ids[0]):
            return finish("FAILED", url)
        identity = ids[0]
        folder = DEST / MODES[mode][0]
        folder.mkdir(exist_ok=True)
        ext = "mp3" if mode == "mp3" else "mp4"
        expected = folder / f"{identity}.{ext}"
        lock = BASE / (hashlib.sha256(f"{identity}:{mode}".encode()).hexdigest() + ".lock")
        with lock.open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            candidates = [expected]
            if mode == "best" and identity.lower().startswith("facebook_"):
                candidates.append(DEST / ("FB_" + identity.split("_",1)[1] + ".mp4"))
            for path in candidates:
                if path.is_file() and path.stat().st_size > 0:
                    return finish("SKIPPED", str(path))
            with tempfile.TemporaryDirectory(dir=BASE) as tmp:
                result = Path(tmp) / "result"
                p = subprocess.run(cmd(mode, folder, result, url, identity))
                if p.returncode == 0 and result.exists():
                    out = result.read_text().strip().splitlines()
                    if out:
                        path = Path(out[-1])
                        if path.is_file() and path.stat().st_size and path.suffix == "." + ext:
                            return finish("SUCCESS", str(path))
            return finish("FAILED", url)
    except (OSError, ValueError) as e:
        print(f"Error: {e}")
        return finish("FAILED", url)

def batch_download(lines, mode, c):
    urls = list(dict.fromkeys(u for line in lines if (u := url_from(line))))
    counts = dict.fromkeys(("SUCCESS","SKIPPED","FAILED"),0)
    if not urls:
        return counts
    print(f"Starting {len(urls)} parallel jobs (no fixed software cap).", flush=True)
    with cf.ThreadPoolExecutor(max_workers=len(urls)) as executor:
        jobs = [executor.submit(download,u,mode,c,True) for u in urls]
        for job in cf.as_completed(jobs):
            try:
                counts[job.result()] += 1
            except Exception as e:
                print(f"Job failed: {e}")
                counts["FAILED"] += 1
    summary = " | ".join(f"{k}: {v}" for k,v in counts.items())
    print(summary)
    notify(c, "Batch finished: " + summary)
    return counts

def pick():
    print("1. BEST  2. HD (up to 1080p)  3. SD (up to 480p)  4. MP3")
    return {"1":"best","2":"hd","3":"sd","4":"mp3"}.get(input("Quality: ").strip(),"best")

def pause():
    input("Press Enter to continue...")

def update():
    with tempfile.TemporaryDirectory() as tmp:
        version = Path(tmp)/"VERSION"
        installer = Path(tmp)/"install.sh"
        def fetch(name, path):
            return subprocess.run(["curl","-fsSL","--retry","3","--max-time","60",f"{REPO}/{name}","-o",str(path)]).returncode == 0
        if not fetch("VERSION",version):
            print("Update source unavailable (repository must be accessible).")
            return
        remote = version.read_text().strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+",remote):
            print("Invalid remote version.")
            return
        if tuple(map(int,remote.split("."))) <= tuple(map(int,VERSION.split("."))):
            print(f"Already up to date: {VERSION}")
            return
        if input(f"Install v{remote} from the project repository? (y/n): ").lower() != "y":
            return
        if fetch("install.sh",installer):
            subprocess.run(["bash",str(installer),"--no-launch"])

def settings(c):
    while True:
        print(f"1. Auto Open: {c['AUTO_OPEN']}\n2. Notification: {c['NOTIFY']}\n3. Share Quality: {c['DEFAULT_MODE']}\n4. Test notification\n5. Clear history\n0. Back")
        s=input("Select: ")
        if s=="0": return
        if s=="1": c["AUTO_OPEN"]=str(1-int(c["AUTO_OPEN"]))
        elif s=="2": c["NOTIFY"]=str(1-int(c["NOTIFY"]))
        elif s=="3": c["DEFAULT_MODE"]=pick()
        elif s=="4": print("Notification command completed" if optional(["termux-notification","--title","Downloader test","--content","Test"]) else "Check Termux:API and notification permissions.")
        elif s=="5" and input("Clear history? (y/n): ")=="y":
            with HISTORY.open("r+") as f:
                fcntl.flock(f,fcntl.LOCK_EX)
                f.truncate(0)
        save(c)

def main():
    if sys.argv[1:] == ["--version"]:
        print(VERSION)
        return
    setup()
    c=config()
    if sys.argv[1:] == ["update"]:
        update()
        return
    if len(sys.argv)>1:
        download(" ".join(sys.argv[1:]),c["DEFAULT_MODE"],c)
        return
    while True:
        print(f"\n{'='*36}\n UNIVERSAL VIDEO DOWNLOADER v{VERSION}\n Facebook | YouTube | TikTok\n Unlimited parallel | FREE\n{'='*36}\nUse only media you own or have permission to download.")
        print("[1] BEST MP4\n[2] HD MP4\n[3] SD MP4\n[4] MP3\n[5] Unlimited Batch\n[6] History\n[7] Download Folder\n[8] Settings\n[9] Update Engine\n[10] System Check\n[11] Update App\n[0] Exit")
        choice=input("Select: ").strip()
        if choice=="0": return
        if choice in ("1","2","3","4"):
            download(input("Paste video link: "),{"1":"best","2":"hd","3":"sd","4":"mp3"}[choice],c)
        elif choice=="5":
            mode=pick()
            lines=[]
            print("Paste one link per line; blank line starts.")
            while (line:=input().strip()): lines.append(line)
            n=len(set(filter(None,map(url_from,lines))))
            if n>20 and input(f"{n} jobs may overload the phone. Start all? (y/n): ").lower()!="y": continue
            batch_download(lines,mode,c)
        elif choice=="6": print("".join(HISTORY.read_text().splitlines(keepends=True)[-100:]) or "No history yet.")
        elif choice=="7":
            print(DEST)
            optional(["termux-open",str(DEST)])
        elif choice=="8": settings(c)
        elif choice=="9": subprocess.run([sys.executable,"-m","pip","install","-U","yt-dlp[default]"])
        elif choice=="10":
            print(f"Python: {sys.version.split()[0]}\nStorage: {DEST}\nParallel: unlimited\nShare handler: {(HOME/'bin/termux-url-opener').exists()}")
            subprocess.run(ENGINE+["--version"])
            subprocess.run(["ffmpeg","-version"])
        elif choice=="11": update(); return
        else: continue
        pause()

if __name__=="__main__":
    try:
        main()
    except (EOFError,KeyboardInterrupt):
        print("\nClosed.")
    except RuntimeError as e:
        print(e,file=sys.stderr)
        sys.exit(1)
