# Changelog
## 1.6.0 — Visual lessons and MP4 conversion
- Added licensed chord/scale GIF animations and fingering-photo practice cards; separate source types and folders.
- Live metadata: 124 eligible sources (12 videos, 18 animations, 94 photos); no claim of 100 recorded videos.
- H.264 MP4 conversion, reuse previous original WebM downloads, preserve source originals and attribution, verify derivative hash; silent visual cards.
- 17 tests pass including synthetic FFmpeg conversions; Android acceptance remains to be tested.

## 1.5.0 — Auto Guitar Lesson Finder
- Official Commons API search and automatic eligible original technique exercise downloads (Strumming and Fingerstyle).
- Separate Auto_Commons folders, attribution, verified size/hash, retry and duplicate checks.
- Honest target/shortfall reporting; 12 eligible videos verified via live metadata at release. No Facebook search scraping.
- Preserve v1.4.0 features and unlimited manual batch. 13 mocked tests pass; live Android downloads not tested.

## 1.4.0 — Guitar Lesson Collection
- Separate Guitar_Lessons folders; category search shortcuts, URL catalog and selected authorized batch downloads.
- Full Facebook search automation unavailable; browser search and manual import instead.
- Existing downloader, history, downloads, updates and unlimited batches preserved.

## 1.3.2 — GitHub distribution preparation
- Preserve menu, storage directories, share handler, history, settings, duplicate checks, retries and unlimited batch from v1.3.2.
- Python implementation with safe config parsing, URL validation, per-video file locks and separate engine/application updates.
- Installer checks syntax, preserves old files and backs up existing launchers.
- Mock test suite covers 2, 5, 10 and 25 concurrent jobs and duplicate behavior.
- Actual Android and platform downloads are not yet verified.
