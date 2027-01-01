import unittest
from unittest.mock import patch
from pathlib import Path
import sys
import tempfile
import subprocess
import threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import downloader as d

class TestDownloader(unittest.TestCase):
    def test_urls(self):
        self.assertEqual(d.url_from("Share https://www.facebook.com/share/r/abc/"),"https://www.facebook.com/share/r/abc/")
        self.assertIsNone(d.url_from("https://facebook.com.evil.test/x"))
        self.assertIsNone(d.url_from("https://facebook.com@evil.test/x"))
        for u in ["https://youtu.be/abc","https://www.tiktok.com/@user/video/123","https://fb.watch/abc"]:
            self.assertEqual(d.url_from(u),u)

    def test_modes(self):
        for mode in d.MODES:
            command=d.cmd(mode,Path("/tmp"),Path("/tmp/result"),"https://youtu.be/abc","Youtube_abc")
            self.assertIn("--continue",command)
            self.assertIn("--retries",command)
            self.assertIn("--no-overwrites",command)
            self.assertIn("%(extractor_key)s_%(id)s.%(ext)s",command)
            self.assertIn("mp3" if mode=="mp3" else "mp4",command)

    def test_unlimited_parallel_and_unique(self):
        for n in (2,5,10,25):
            barrier=threading.Barrier(n)
            c=d.DEFAULTS.copy()
            c["NOTIFY"]="0"
            urls=[f"https://youtu.be/x{i}" for i in range(n)]
            def mock_download(*args):
                barrier.wait(timeout=5)
                return "SUCCESS"
            with patch.object(d,"download",side_effect=mock_download):
                count=d.batch_download(urls+[urls[0]],"best",c)
                self.assertEqual(count,{"SUCCESS":n,"SKIPPED":0,"FAILED":0})

    def test_output_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base"; base.mkdir()
            dest=Path(tmp)/"dest"; dest.mkdir()
            history=base/"history.txt"
            c={"AUTO_OPEN":"0","NOTIFY":"0","DEFAULT_MODE":"best"}
            def fake_run(args,**kw):
                if "--simulate" in args:
                    return subprocess.CompletedProcess(args,0,stdout="Facebook_123\n")
                folder=Path(args[args.index("-P")+1])
                out=folder/"Facebook_123.mp4";out.write_bytes(b"mock")
                result=Path(args[args.index("--print-to-file")+2]);result.write_text(str(out))
                return subprocess.CompletedProcess(args,0)
            with patch.multiple(d,BASE=base,DEST=dest,HISTORY=history), patch.object(d.subprocess,"run",side_effect=fake_run):
                self.assertEqual(d.download("https://fb.watch/x","best",c),"SUCCESS")
                self.assertEqual(d.download("https://fb.watch/x","best",c),"SKIPPED")
                self.assertIn("SUCCESS",history.read_text())
                self.assertIn("SKIPPED",history.read_text())
    def test_legacy_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base";base.mkdir()
            dest=Path(tmp)/"dest";dest.mkdir()
            (dest/"FB_123.mp4").write_bytes(b"mock")
            c={"AUTO_OPEN":"0","NOTIFY":"0","DEFAULT_MODE":"best"}
            with patch.multiple(d,BASE=base,DEST=dest,HISTORY=base/"history.txt"), patch.object(d.subprocess,"run",return_value=subprocess.CompletedProcess([],0,stdout="Facebook_123\n")) as run:
                self.assertEqual(d.download("https://fb.watch/x","best",c),"SKIPPED")
                self.assertEqual(run.call_count,1)

    def test_config_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"settings.conf"
            file.write_text("NOTIFY=0\nDEFAULT_MODE=sd\nAUTO_OPEN=bad\nMAX_PARALLEL=10\n")
            with patch.multiple(d,BASE=Path(tmp),CONFIG=file):
                config=d.config()
                self.assertEqual(config,{"NOTIFY":"0","DEFAULT_MODE":"sd","AUTO_OPEN":"1"})
                d.save(config)
                self.assertEqual(d.config(),config)

    def test_guitar_url_normalization(self):
        self.assertEqual(d.guitar_url("https://m.facebook.com/reel/123?tracking=abc"), "https://www.facebook.com/reel/123/")
        self.assertEqual(d.guitar_url("https://facebook.com/reels/123/"), "https://www.facebook.com/reel/123/")
        self.assertIsNone(d.guitar_url("https://www.facebook.com/search/videos/?q=guitar"))
        self.assertIsNone(d.guitar_url("https://youtu.be/abc"))

    def test_guitar_folders_catalog_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base"; base.mkdir()
            guitar=Path(tmp)/"Guitar_Lessons"
            with patch.multiple(d,BASE=base,GUITAR_ROOT=guitar):
                d.guitar_setup()
                self.assertTrue(all((guitar/k).is_dir() for k in d.GUITAR_CATEGORIES))
                self.assertEqual(d.guitar_import("01_Basic_Chords",["https://facebook.com/reel/123","https://m.facebook.com/reel/123?x=1","bad"]),1)
                self.assertEqual(d.guitar_import("03_Scales",["https://facebook.com/reel/123","https://fb.watch/abc/"]),1)
                self.assertEqual(len(d.guitar_catalog()),2)
                self.assertTrue((guitar/"lesson_links.csv").exists())
                self.assertIn("q=", d.guitar_search_url("03_Scales","Amit"))

    def test_guitar_category_download_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base"; base.mkdir()
            dest=Path(tmp)/"normal"; dest.mkdir()
            guitar=Path(tmp)/"Guitar_Lessons"
            c={"AUTO_OPEN":"0","NOTIFY":"0","DEFAULT_MODE":"best"}
            def fake_run(args,**kw):
                if "--simulate" in args:
                    return subprocess.CompletedProcess(args,0,stdout="Facebook_123\n")
                folder=Path(args[args.index("-P")+1])
                out=folder/"Facebook_123.mp4";out.write_bytes(b"mock")
                Path(args[args.index("--print-to-file")+2]).write_text(str(out))
                return subprocess.CompletedProcess(args,0)
            with patch.multiple(d,BASE=base,DEST=dest,GUITAR_ROOT=guitar,HISTORY=base/"history.txt"), patch.object(d.subprocess,"run",side_effect=fake_run):
                self.assertEqual(d.download("https://fb.watch/x","hd",c,True,"01_Basic_Chords"),"SUCCESS")
                self.assertTrue((guitar/"01_Basic_Chords"/"HD"/"Facebook_123.mp4").exists())
                self.assertEqual(d.download("https://fb.watch/x","hd",c,True,"03_Scales"),"SKIPPED")
                self.assertFalse(list(dest.rglob("*.mp4")))

if __name__=="__main__": unittest.main()
