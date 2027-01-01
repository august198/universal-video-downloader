#!/usr/bin/env python3
"""Universal Video Downloader for Termux. Authorized media only."""
import concurrent.futures as cf
import datetime as dt
import csv
import fcntl
import hashlib
import html
import json
import time
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit, urlencode, parse_qs, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

VERSION = "1.5.0"
REPO = "https://raw.githubusercontent.com/august198/universal-video-downloader/main"
HOME = Path.home()
BASE = HOME / ".fb_downloader"
DEST = HOME / "storage/downloads/Facebook_Reels"
GUITAR_ROOT = HOME / "storage/downloads/Guitar_Lessons"
GUITAR_CATEGORIES = {
    "01_Basic_Chords": "beginner guitar open chords chord diagram",
    "02_Chord_Progressions": "guitar basic chord progression practice",
    "03_Scales": "guitar major minor pentatonic scale finger exercise",
    "04_Strumming": "guitar beginner strumming pattern exercise",
    "05_Fingerstyle": "guitar beginner fingerpicking exercise",
    "06_Finger_Exercises": "guitar finger independence exercise",
    "07_Barre_Chords": "guitar barre chord beginner lesson",
}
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
    guitar_setup()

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

def download(raw, mode, c, batch=False, category=None):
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
        if category is not None and category not in GUITAR_CATEGORIES:
            return finish("FAILED", "Invalid guitar category")
        folder = (GUITAR_ROOT / category if category else DEST) / MODES[mode][0]
        folder.mkdir(parents=True, exist_ok=True)
        ext = "mp3" if mode == "mp3" else "mp4"
        expected = folder / f"{identity}.{ext}"
        lock = BASE / (hashlib.sha256(f"{identity}:{mode}".encode()).hexdigest() + ".lock")
        with lock.open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            candidates = [expected]
            if category:
                candidates.extend(GUITAR_ROOT / cat / MODES[mode][0] / expected.name
                                  for cat in GUITAR_CATEGORIES if cat != category)
            if not category and mode == "best" and identity.lower().startswith("facebook_"):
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

def guitar_url(raw):
    """Accept Facebook video/reel URLs only; do not fetch or resolve them."""
    url = url_from(raw)
    if not url:
        return None
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    if host == "fb.watch":
        return "https://fb.watch" + p.path.rstrip("/") + "/"
    if host != "facebook.com" and not host.endswith(".facebook.com"):
        return None
    match = re.search(r"/reels?/(\d+)(?:/|$)", p.path)
    if match:
        return "https://www.facebook.com/reel/" + match.group(1) + "/"
    if p.path.rstrip("/") in ("/watch", "/video.php"):
        v = parse_qs(p.query).get("v", [""])[0]
        if v.isdigit():
            return "https://www.facebook.com/watch/?v=" + v
    if re.search(r"/videos/\d+(?:/|$)", p.path):
        return "https://www.facebook.com" + p.path.rstrip("/")
    if re.match(r"^/share/(r|v)/[A-Za-z0-9_-]+/?$", p.path):
        return "https://www.facebook.com" + p.path.rstrip("/") + "/"
    return None

def guitar_setup():
    GUITAR_ROOT.mkdir(parents=True, exist_ok=True)
    for key in GUITAR_CATEGORIES:
        (GUITAR_ROOT / key).mkdir(exist_ok=True)

def guitar_catalog():
    file = GUITAR_ROOT / "lesson_links.csv"
    if not file.exists():
        return []
    with file.open(newline="", encoding="utf-8") as f:
        return [(r["category"], r["url"]) for r in csv.DictReader(f)
                if r.get("category") in GUITAR_CATEGORIES and guitar_url(r.get("url",""))]

def guitar_import(category, lines):
    if category not in GUITAR_CATEGORIES: raise ValueError("Invalid category")
    guitar_setup()
    with (BASE / "guitar_catalog.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = guitar_catalog()
        seen = {guitar_url(url) for _, url in rows}
        added = 0
        for line in lines:
            url = guitar_url(line)
            if url and url not in seen:
                rows.append((category, url))
                seen.add(url)
                added += 1
        tmp = GUITAR_ROOT / ".lesson_links.tmp"
        with tmp.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(("category", "url"))
            writer.writerows(rows)
        os.replace(tmp, GUITAR_ROOT / "lesson_links.csv")
        return added

def guitar_search_url(category, keyword=""):
    query = GUITAR_CATEGORIES[category] + (" " + keyword.strip() if keyword.strip() else "")
    return "https://www.facebook.com/search/videos/?" + urlencode({"q": query})

def guitar_category():
    for i, key in enumerate(GUITAR_CATEGORIES, 1):
        print(f"[{i}] {key[3:].replace('_',' ')}")
    n = input("Category (0 = back): ").strip()
    return list(GUITAR_CATEGORIES)[int(n)-1] if n in tuple(str(i) for i in range(1,8)) else None

# Auto discovery is deliberately restricted to original, openly licensed
# technique exercises. Generic song/cover search is not used.
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_AGENT = "UniversalVideoDownloader/1.5.0 (https://github.com/august198/universal-video-downloader)"
COMMONS_SOURCES = ("Guitar lessons", "Guitar strumming", "Fingerstyle guitar")
COMMONS_STRUM = "04_Strumming"
COMMONS_FINGER = "05_Fingerstyle"

def commons_request(url, host):
    """Do not send requests or follow redirects outside the expected host."""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != host or parsed.username
            or parsed.password):
        raise ValueError("Unexpected Commons URL")
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    return build_opener(NoRedirect()).open(
        Request(url, headers={"User-Agent": COMMONS_AGENT}), timeout=30)

def commons_query(params):
    url = COMMONS_API + "?" + urlencode(params)
    for attempt in range(3):
        try:
            with commons_request(url, "commons.wikimedia.org") as response:
                data = json.load(response)
            if "error" in data:
                raise OSError(str(data["error"].get("code", "API error")))
            return data
        except (OSError, ValueError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))

def commons_candidate(page):
    """Accept only known basic exercise title families by their original creator."""
    title = page.get("title", "")
    name = title.removeprefix("File:")
    if title == name:
        return None
    if re.fullmatch(r"(?:Chitarra (?:esercizio|es) preparatorio strumming \d+|Esercizio \d+ preparatorio (?:allo )?strumming chitarra|Esercizio chitarra strum \d+)\.webm", name, re.I):
        category = COMMONS_STRUM
    elif re.fullmatch(r"Fingerpicking pattern \d+ [a-z -]+ chitarra\.webm", name, re.I):
        category = COMMONS_FINGER
    else:
        return None
    info = next(iter(page.get("imageinfo", [])), {})
    meta = info.get("extmetadata", {})
    def val(key):
        return html.unescape(re.sub(r"<[^>]*>", "", meta.get(key, {}).get("value", ""))).strip()
    license_url = val("LicenseUrl").rstrip("/")
    url = info.get("url", "")
    p = urlsplit(url)
    sha = info.get("sha1", "")
    size = info.get("size", 0)
    if (val("Credit").lower() != "own work" or val("Artist") != "Elenaf"
            or val("Restrictions") or val("LicenseShortName") != "CC BY-SA 3.0"
            or license_url != "https://creativecommons.org/licenses/by-sa/3.0"
            or p.scheme != "https" or p.netloc != "upload.wikimedia.org"
            or not p.path.startswith("/wikipedia/commons/") or not p.path.lower().endswith(".webm")
            or info.get("mime") != "video/webm"
            or not re.fullmatch(r"[a-f0-9]{40}", sha)
            or not isinstance(size, int) or not 0 < size <= 100_000_000):
        return None
    source = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_"), safe=":")
    return {"category": category, "title": title, "url": url, "source": source,
            "sha1": sha, "size": size, "author": "Elenaf",
            "license": val("LicenseShortName"), "license_url": license_url}

def commons_find(categories, report=print):
    found = {}
    for group in COMMONS_SOURCES:
        report("Searching Wikimedia Commons: " + group)
        params = {"action": "query", "format": "json", "formatversion": 2,
                  "generator": "categorymembers", "gcmtitle": "Category:" + group,
                  "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo",
                  "iiprop": "url|size|mime|sha1|extmetadata", "iiextmetadatafilter":
                  "Artist|Credit|LicenseShortName|LicenseUrl|Restrictions", "maxlag": 5}
        try:
            while True:
                data = commons_query(params)
                for page in data.get("query", {}).get("pages", []):
                    item = commons_candidate(page)
                    if item and item["category"] in categories:
                        found.setdefault(item["sha1"], item)
                if "continue" not in data:
                    break
                params.update(data["continue"])
        except (OSError, ValueError) as exc:
            report(f"Source unavailable ({group}): {exc}")
    return sorted(found.values(), key=lambda x: (x["category"], x["title"]))

def commons_file_valid(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as f:
        digest = hashlib.sha1()
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest() == item["sha1"]

def commons_download(item):
    folder = GUITAR_ROOT / item["category"] / "Auto_Commons"
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-zA-Z0-9_-]+", "_", item["title"][5:-5]).strip("_")
    path = folder / f"{name}_{item['sha1'][:10]}.webm"
    with (BASE / ("commons-" + item["sha1"] + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        credit = path.with_suffix(".txt")
        credit.write_text(
            f"Title: {item['title']}\nAuthor: {item['author']}\nSource: {item['source']}\n"
            f"License: {item['license']}\n{item['license_url']}\nChanges: none (original file)\n",
            encoding="utf-8")
        if commons_file_valid(path, item):
            history("SKIPPED", "commons", str(path))
            return "SKIPPED"
        part = path.with_suffix(".webm.part")
        for attempt in range(3):
            try:
                with commons_request(item["url"], "upload.wikimedia.org") as response, part.open("wb") as f:
                    total = 0
                    for chunk in iter(lambda: response.read(65536), b""):
                        total += len(chunk)
                        if total > item["size"]:
                            raise OSError("File exceeds verified size")
                        f.write(chunk)
                if not commons_file_valid(part, item):
                    raise OSError("Source hash/size mismatch")
                os.replace(part, path)
                history("SUCCESS", "commons", str(path))
                print("SUCCESS:", path.name, flush=True)
                return "SUCCESS"
            except (OSError, ValueError) as exc:
                part.unlink(missing_ok=True)
                print(f"Retry {attempt+1}/3: {exc}")
                if isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                    break
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
        history("FAILED", "commons", item["source"])
        return "FAILED"

def commons_run(categories, target, c):
    items = commons_find(categories)
    print(f"Found {len(items)} eligible unique lessons; target {target}.")
    counts = dict.fromkeys(("SUCCESS", "SKIPPED", "FAILED"), 0)
    for item in items:
        if counts["SUCCESS"] + counts["SKIPPED"] >= target:
            break
        try:
            status = commons_download(item)
        except (OSError, ValueError) as exc:
            print(f"FAILED: {exc}")
            status = "FAILED"
        counts[status] += 1
    total = counts["SUCCESS"] + counts["SKIPPED"]
    summary = f"Ready {total}/{target} | New {counts['SUCCESS']} | Existing {counts['SKIPPED']} | Failed {counts['FAILED']}"
    print(summary)
    if total < target:
        print(f"Shortfall: {target-total}. No unverified clips added.")
    notify(c, "Auto guitar lessons: " + summary)
    return counts

def commons_menu(c):
    print("\nAUTO GUITAR LESSON FINDER | FREE\nSource: Wikimedia Commons; original licensed exercises only.")
    print("1. All supported categories\n2. Strumming\n3. Fingerstyle\n0. Back")
    choice = input("Select: ").strip()
    categories = {"1": (COMMONS_STRUM, COMMONS_FINGER),
                  "2": (COMMONS_STRUM,), "3": (COMMONS_FINGER,)}.get(choice)
    if not categories:
        return
    try:
        target = int(input("Target (50/100/custom, Enter = 100): ").strip() or "100")
        if target < 1:
            raise ValueError
    except ValueError:
        print("Enter a positive number.")
        return
    print("Auto-downloads original WebM files with attribution in separate category folders.\n"
          "No Facebook scraping, no songs, and no guarantee of 50/100 matching videos.")
    if input("Start auto search and download? (y/n): ").strip().lower() == "y":
        commons_run(categories, target, c)


def guitar_menu(c):
    guitar_setup()
    target_file = BASE / "guitar_target.txt"
    try:
        target = int(target_file.read_text().strip())
        if target <= 0: raise ValueError
    except (OSError, ValueError):
        target = 100
    while True:
        rows = guitar_catalog()
        print(f"\nGUITAR LESSON COLLECTION | {len(rows)}/{target} links\nFolder: {GUITAR_ROOT}")
        print("[1] Open Facebook lesson search by category\n[2] Import/paste lesson links by category\n[3] View saved links and folders\n[4] Download selected authorized lessons\n[5] Set collection target (50/100/custom)\n[6] Open Guitar Lessons folder\n[7] Auto Guitar Lesson Finder (Commons)\n[0] Back")
        choice = input("Select: ").strip()
        if choice == "0":
            return
        if choice == "1":
            cat = guitar_category()
            if cat:
                url = guitar_search_url(cat, input("Optional creator/keyword (Enter to skip): "))
                print("Facebook search results open in your browser. Copy lesson links; then use option 2.")
                print(url)
                optional(["termux-open-url", url])
        elif choice == "2":
            cat = guitar_category()
            if not cat:
                continue
            lines = []
            print("Paste Facebook video/reel links, one per line. Blank line saves.")
            while (line := input().strip()):
                lines.append(line)
            print(f"Added {guitar_import(cat, lines)} unique links (not downloaded).")
        elif choice == "3":
            for i, (cat, url) in enumerate(rows, 1):
                print(f"{i}. [{cat}] {url}")
            print("Saved CSV:", GUITAR_ROOT / "lesson_links.csv")
        elif choice == "4":
            if not rows:
                print("No saved links. Search and import first.")
                continue
            for i, (cat,url) in enumerate(rows,1):
                print(f"{i}. [{cat}] {url}")
            print("Review the clips first; select only lessons you own or have permission to download.")
            raw = input("Enter authorized row numbers separated by spaces, ALL if every listed lesson is authorized, or 0: ").strip()
            if not raw or raw == "0":
                continue
            try:
                ids = list(range(1,len(rows)+1)) if raw.lower()=="all" else list(dict.fromkeys(int(n) for n in raw.split()))
                if any(i < 1 or i > len(rows) for i in ids):
                    raise ValueError
            except ValueError:
                print("Invalid selection."); continue
            selected = [rows[i-1] for i in ids]
            if input(f"Confirm permission for all {len(selected)} selected videos? (yes/no): ").strip().lower() != "yes":
                continue
            mode = pick()
            if mode == "mp3":
                print("Guitar lesson collection saves videos only."); continue
            if len(selected)>20 and input("Many jobs may overload the phone. Start all? (y/n): ").lower()!="y":
                continue
            counts = dict.fromkeys(("SUCCESS", "SKIPPED", "FAILED"), 0)
            with cf.ThreadPoolExecutor(max_workers=len(selected)) as executor:
                jobs = [executor.submit(download, url, mode, c, True, cat) for cat,url in selected]
                for job in cf.as_completed(jobs):
                    try:
                        counts[job.result()] += 1
                    except Exception as e:
                        print(f"Job failed: {e}")
                        counts["FAILED"] += 1
            print(counts)
            notify(c, "Guitar lessons finished: " + str(counts))
        elif choice == "5":
            try:
                n = int(input("Target (e.g. 50 or 100): "))
                if n <= 0: raise ValueError
                target = n
                target_file.write_text(str(n)+"\n")
            except ValueError:
                print("Enter a positive number.")
        elif choice == "7":
            commons_menu(c)
        elif choice == "6":
            print(GUITAR_ROOT)
            optional(["termux-open", str(GUITAR_ROOT)])
        else:
            print("Invalid option.")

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
    if sys.argv[1:] == ["guitar-auto"]:
        commons_menu(c)
        return
    if sys.argv[1:] == ["guitar"]:
        guitar_menu(c)
        return
    if len(sys.argv)>1:
        download(" ".join(sys.argv[1:]),c["DEFAULT_MODE"],c)
        return
    while True:
        print(f"\n{'='*36}\n UNIVERSAL VIDEO DOWNLOADER v{VERSION}\n Facebook | YouTube | TikTok\n Unlimited parallel | FREE\n{'='*36}\nUse only media you own or have permission to download.")
        print("[1] BEST MP4\n[2] HD MP4\n[3] SD MP4\n[4] MP3\n[5] Unlimited Batch\n[6] History\n[7] Download Folder\n[8] Settings\n[9] Update Engine\n[10] System Check\n[11] Update App\n[12] Guitar Lessons\n[0] Exit")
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
        elif choice=="12": guitar_menu(c)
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
