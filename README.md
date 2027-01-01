# Universal Video Downloader v1.6.0

Free Android Termux utility for downloading **your own or authorized** Facebook/Reels, YouTube/Shorts and TikTok media. No paid API or root. Respect platform rules, copyright and access restrictions; no login bypass.

## Install

Install Termux from its official distribution (e.g. F-Droid). For notifications, install Termux:API from the same distribution/signing source and grant notification permissions.

**After this repository is published or otherwise accessible:**

```bash
pkg install -y curl && curl -fsSL https://raw.githubusercontent.com/august198/universal-video-downloader/main/install.sh -o ~/uvd-install.sh && bash ~/uvd-install.sh
```

For an offline project ZIP of these source files, extract it and run `bash install.sh` from its directory (dependency installation requires internet). Private repository raw URLs are not publicly accessible. Do not share credentials or tokens.

After installation use:

```bash
fb
```

For a new version, use `fb update` (or menu 11); menu 9 updates yt-dlp independently. The app asks before installing a newer version. The installer backs up existing code and keeps downloads, settings and history. The update source is the project's main branch; review repository changes before accepting updates.

## Features
- BEST MP4, HD up to 1080p, SD up to 480p, MP3.
- Batch: one link per line; blank line starts all unique jobs. No app-defined concurrency cap. More than 20 requires confirmation. Device, storage, internet and provider limits still apply.
- Share from platform app via Android's system share sheet → Termux (uses default quality in settings); not all app/share versions expose it.
- Retry requests up to 10 times; resume supported where yt-dlp/server permit.
- Duplicate checks by extractor/video ID and quality; old v1.2 BEST files also recognized. No existing media deleted.
- Short filenames, persistent history, single-file auto-open and optional download notifications. Batch gets a summary notification; auto-open disabled during batch.
- Download path: Internal Storage/Download/Facebook_Reels/{BEST,HD,SD,MP3}.

## မြန်မာလို အသုံးပြုပုံ
1. Termux မှာ installer command ကို တစ်ခါပဲ ထည့်ပါ။
2. Storage permission ခွင့်ပြုပါ။
3. နောက်ပိုင်း `fb` လို့ စာလုံးအသေးနဲ့ ရိုက်ပါ။
4. Video Quality ရွေးပြီး Link ထည့်ပါ။ Batch သုံးရန် menu 5 → quality → Link တစ်ကြောင်းစီ → Enter အလွတ်။
5. Update ရှိမရှိ စစ်ရန် `fb update`။

## Troubleshooting
- Storage missing: run `termux-setup-storage`, allow access, rerun installer.
- Notification missing: install compatible Termux:API; use Settings → Test notification.
- Site rejects requests or format unavailable: update engine, use supported authorized media; don't bypass access restrictions. YouTube may require a supported JavaScript runtime; installer attempts optional Node.js installation.
- High concurrency: fewer links per batch may help. Unlimited is not a guarantee of unlimited hardware capacity.
- MP4 remux does not transcode incompatible codecs; some files may not play in all Android players.

## Tests
`bash -n install.sh` and `python -m unittest discover -s tests -v`. Tests use mocked downloads, no live media. Real Android acceptance tests remain necessary.

## Distribution
Project files are free to use and share for authorized downloading. Third-party dependencies have their own licenses; users install them separately. No paid feature or API key.

## Guitar lesson collection (v1.4.0)

Run `fb guitar` or choose **12 — Guitar Lessons**. The new folder is separate
from the original Facebook_Reels folder:

```
Download/Guitar_Lessons/
  01_Basic_Chords/
  02_Chord_Progressions/
  03_Scales/
  04_Strumming/
  05_Fingerstyle/
  06_Finger_Exercises/
  07_Barre_Chords/
  lesson_links.csv
```

Each downloaded video goes in its category's BEST, HD or SD subfolder. All
folders are created when the updated app starts. Search opens Facebook's
own video-search page with the selected lesson topic and optional creator
keyword. Facebook search discovery is **not automated**: public indexing
was blocked and no free supported Facebook Reels search API was established.
Copy the links from search results and paste them into the selected category,
one per line; blank line saves. The catalog deduplicates canonical URLs and
can track 50, 100 or any positive custom target (a goal, not a cap).
View the CSV or use the menu to review saved links. Only select original
lessons you own or have permission to download; do not download copyrighted
song performances or protected music. Choose authorized row numbers, or ALL
if you have permission for every row, then confirm and choose quality.
Downloads retain the per-video duplicate check across guitar categories.
No login bypass or automatic extraction of Facebook search results is used.
The app has not been tested against live Android/Facebook search.

## Auto Guitar Lesson Finder (v1.5.0)

Run `fb guitar-auto` or `fb guitar` → **7 – Auto Guitar Lesson Finder**.
Choose both supported categories, Strumming, or Fingerstyle; enter the desired
total (50 / 100 / custom), then confirm once. No manual links are needed.

- Searches the official Wikimedia Commons MediaWiki API in Guitar lessons,
  Guitar strumming, and Fingerstyle guitar. Free and no API key.
- Only the matching original basic-exercise series by Elenaf with explicit
  CC BY-SA 3.0, own-work credit, unrestricted metadata and WebM video is
  eligible. Song covers, unknown authors and other results are excluded.
- Original resolution and WebM format are retained; no upscaling or conversion.
- Saved separately in `Download/Guitar_Lessons/04_Strumming/Auto_Commons/`
  and `Download/Guitar_Lessons/05_Fingerstyle/Auto_Commons/`.
- An attribution .txt sidecar is saved with each video; retain it when sharing.
- Checks SHA-1 and source size before saving, skips existing identical files,
  retries a failed transfer up to three attempts, and sends a summary notification.
  The auto source runs sequentially to be gentle on the service and phone;
  existing unlimited manual batch mode remains unchanged.
- Targets are goals, not guarantees. Live metadata check at release found
  12 eligible videos (7 strumming, 5 fingerpicking). This is not a Facebook
  Reels scraper; no chords/scales auto-source has been validated yet.
  Existing seven manual categories and existing downloads are unchanged.

Sources: https://commons.wikimedia.org/wiki/Category:Guitar_lessons
and https://commons.wikimedia.org/wiki/Category:Guitar_strumming ;
https://commons.wikimedia.org/wiki/Category:Fingerstyle_guitar .
The free license is https://creativecommons.org/licenses/by-sa/3.0/ .
The source metadata was checked live; Android transfer/playback remains
untested. Automated tests use mock media bytes only (13 tests).

## Auto Guitar Lesson Finder v1.6.0

Run `fb update`, then `fb guitar-auto`. Choose **1 — All lessons**, target
50 or 100, MP4 (default), and confirm. The automatic mode now searches the
original exercise series plus authorized silent visual lessons from:
- [Animated guitar chords](https://commons.wikimedia.org/wiki/Category:Animated_guitar_chords)
- [Photographs of barre chords](https://commons.wikimedia.org/wiki/Category:Photographs_of_barre_chords)
- [Photographs of guitar chords in standard tuning](https://commons.wikimedia.org/wiki/Category:Photographs_of_guitar_chords_in_standard_tuning)
- [Chords for guitar (Alexander Mikhalenko)](https://commons.wikimedia.org/wiki/Category:Chords_for_guitar_(Alexander_Mikhalenko))

Live metadata at release identified 124 unique eligible sources: 12 original
videos, 18 GIF animations and 94 chord-fingering photos. Photos become silent
eight-second still MP4 practice cards, not real recorded videos; GIFs become
silent MP4 animations (up to 20 seconds). The actual video-only mode (8)
continues to have 12 eligible sources at release. All counts are goals and
depend on current source availability. Select one category if preferred.
No automated Facebook search, copyrighted songs or paid APIs.

### Storage and MP4
- Existing v1.5 WebM downloads stay in place. Verified existing originals are
  converted locally without a new media download.
- Original video: `Guitar_Lessons/<category>/Auto_Commons/MP4/`
- Animation: `Guitar_Lessons/<category>/Auto_Animations/MP4/`
- Photo practice card: `Guitar_Lessons/<category>/Auto_Photo_Cards/MP4/`
- Visual originals are retained in the respective `Originals/` subfolders.
  Original video files remain in their existing Auto_Commons folders.
- MP4 uses H.264 and AAC when source video contains audio, 720x720 fit/pad,
  preserving aspect ratio. GIF and photo derivatives are silent.
- Keep the attribution text files with the originals and derivatives; adapted
  files retain the source CC BY-SA license. A JSON sidecar tracks each MP4
  source identity and content digest; it prevents repeat conversion and checks
  integrity. A failed conversion leaves the original intact.
- Select n at the MP4 prompt to save originals only (WebM/GIF/JPEG).
- The automatic mode runs sequentially. Unlimited manual batch, platform
  support, settings, history and saved videos are unchanged.

Tests: 17 tests pass including synthetic WebM/GIF/JPEG conversion,
attribution, receipt validation, category and dedup checks. Live metadata
was checked but the new release has not been tested on the actual phone.
