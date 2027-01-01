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


    @staticmethod
    def commons_page(title="File:Chitarra esercizio preparatorio strumming 1.webm", payload=b"fixture"):
        import hashlib
        return {"title": title, "imageinfo": [{
            "url":"https://upload.wikimedia.org/wikipedia/commons/a/ab/fixture.webm",
            "size":len(payload), "mime":"video/webm", "sha1":hashlib.sha1(payload).hexdigest(),
            "extmetadata":{k:{"value":v} for k,v in {
                "Artist":"<a>Elenaf</a>", "Credit":"Own work",
                "LicenseShortName":"CC BY-SA 3.0",
                "LicenseUrl":"https://creativecommons.org/licenses/by-sa/3.0",
                "Restrictions":""}.items()}}]}

    def test_commons_license_and_song_filter(self):
        p=self.commons_page()
        self.assertEqual(d.commons_candidate(p)["category"],d.COMMONS_STRUM)
        self.assertEqual(d.commons_candidate(self.commons_page("File:Fingerpicking pattern 3 - pa-imi chitarra.webm"))["category"],d.COMMONS_FINGER)
        self.assertIsNone(d.commons_candidate(self.commons_page("File:Song cover guitar.webm")))
        for k,v in [("Artist","unknown"),("Credit","YouTube"),("LicenseUrl",""),("Restrictions","restricted")]:
            p=self.commons_page()
            p["imageinfo"][0]["extmetadata"][k]["value"]=v
            self.assertIsNone(d.commons_candidate(p))
        p=self.commons_page()
        p["imageinfo"][0]["url"]="https://upload.wikimedia.org.evil.test/fixture.webm"
        self.assertIsNone(d.commons_candidate(p))

    def test_commons_search_unique_categories_and_pagination(self):
        p=self.commons_page()
        q=self.commons_page("File:Fingerpicking pattern 2 pami chitarra.webm", b"another fixture")
        first={"query":{"pages":[p]},"continue":{"gcmcontinue":"next","continue":"gcmcontinue||"}}
        second={"query":{"pages":[p,q]}}
        with patch.object(d,"commons_query",side_effect=[first,second,second,second]) as call:
            found=d.commons_find([d.COMMONS_FINGER],report=lambda _:None)
            self.assertEqual(len(found),1)
            self.assertEqual(found[0]["title"],q["title"])
            self.assertEqual(call.call_count,4)

    def test_commons_download_integrity_attribution_retry_and_duplicate(self):
        import io
        payload=b"test bytes, not media"
        item=d.commons_candidate(self.commons_page(payload=payload))
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base";base.mkdir()
            root=Path(tmp)/"Guitar_Lessons"
            with patch.multiple(d,BASE=base,GUITAR_ROOT=root,HISTORY=base/"history.txt"), patch.object(d,"commons_request",side_effect=[io.BytesIO(b"bad"),io.BytesIO(payload)]) as req, patch.object(d.time,"sleep"):
                self.assertEqual(d.commons_download(item),"SUCCESS")
                self.assertEqual(d.commons_download(item),"SKIPPED")
                self.assertEqual(req.call_count,2)
                paths=list(root.rglob("*.webm"))
                self.assertEqual(len(paths),1)
                self.assertEqual(paths[0].read_bytes(),payload)
                self.assertIn("CC BY-SA 3.0",paths[0].with_suffix(".txt").read_text())
                self.assertFalse(list(root.rglob("*.part")))

    def test_commons_target_and_shortfall(self):
        items=[{"title":str(i)} for i in range(3)]
        c=d.DEFAULTS | {"NOTIFY":"0"}
        with patch.object(d,"commons_find",return_value=items), patch.object(d,"commons_download",side_effect=["FAILED","SKIPPED","SUCCESS"]) as job:
            counts=d.commons_run([d.COMMONS_STRUM],100,c)
            self.assertEqual(counts,{"SUCCESS":1,"SKIPPED":1,"FAILED":1})
            self.assertEqual(job.call_count,3)
        with patch.object(d,"commons_find",return_value=items), patch.object(d,"commons_download",return_value="SUCCESS") as job:
            self.assertEqual(d.commons_run([d.COMMONS_STRUM],2,c)["SUCCESS"],2)
            self.assertEqual(job.call_count,2)


    def test_visual_candidate_categories_and_license(self):
        a=self.commons_page("File:Scala Griffbrett ani.gif")
        i=a["imageinfo"][0]; i["mime"]="image/gif"
        i["url"]="https://upload.wikimedia.org/wikipedia/commons/a/ab/example.gif"
        for k,v in {"Artist":"user:Mjchael","Credit":"made by me (Inkscape)","LicenseShortName":"CC BY-SA 2.5","LicenseUrl":"https://creativecommons.org/licenses/by-sa/2.5"}.items():
            i["extmetadata"][k]["value"]=v
        self.assertEqual(d.visual_candidate(a,"Animated guitar chords")["category"],"03_Scales")
        a["title"]="File:Unreviewed song.gif"
        self.assertIsNone(d.visual_candidate(a,"Animated guitar chords"))
        a=self.commons_page("File:Accord C photo.jpg")
        i=a["imageinfo"][0]; i["mime"]="image/jpeg"; i["url"]="https://upload.wikimedia.org/wikipedia/commons/a/ab/example.jpg"
        i["extmetadata"]["Artist"]["value"]="Alexander Mikhalenko"
        self.assertEqual(d.visual_candidate(a,"Photographs of barre chords")["category"],"07_Barre_Chords")
        self.assertEqual(d.visual_candidate(a,"Chords for guitar (Alexander Mikhalenko)")["kind"],"photo")
        i["extmetadata"]["LicenseUrl"]["value"]=""
        self.assertIsNone(d.visual_candidate(a,"Photographs of barre chords"))

    def test_visual_dedup_prioritizes_barre_category(self):
        a=self.commons_page("File:Accord C photo.jpg")
        i=a["imageinfo"][0]; i["mime"]="image/jpeg"; i["url"]="https://upload.wikimedia.org/wikipedia/commons/a/ab/example.jpg"
        i["extmetadata"]["Artist"]["value"]="Alexander Mikhalenko"
        with patch.object(d,"commons_query",return_value={"query":{"pages":[a]}}):
            found=d.visual_find(["01_Basic_Chords","07_Barre_Chords"],report=lambda _:None)
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["category"],"07_Barre_Chords")

    def test_conversion_reuses_existing_source_and_checks_receipt(self):
        import hashlib, shutil
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg not available")
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base"; base.mkdir()
            root=Path(tmp)/"Guitar_Lessons"
            fixture=Path(tmp)/"fixture.webm"
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=blue:s=64x48:r=12","-t","0.4","-c:v","libvpx",str(fixture)],check=True)
            item=d.commons_candidate(self.commons_page(payload=fixture.read_bytes()))
            with patch.multiple(d,BASE=base,GUITAR_ROOT=root,HISTORY=base/"history.txt"), patch.object(d,"commons_request",side_effect=AssertionError("network must not be called")):
                original=d.commons_original_path(item); original.parent.mkdir(parents=True)
                shutil.copyfile(fixture,original)
                self.assertEqual(d.commons_convert(item),"SUCCESS")
                out=d.commons_mp4_path(item)
                self.assertTrue(d.mp4_valid(out,item))
                self.assertTrue(original.exists())
                self.assertEqual(d.commons_convert(item),"SKIPPED")
                out.write_bytes(b"damaged")
                self.assertFalse(d.mp4_valid(out,item))
                self.assertEqual(d.commons_convert(item),"SUCCESS")

    def test_photo_and_animation_outputs_are_silent(self):
        import shutil, hashlib
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg not available")
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/"base";base.mkdir()
            for kind,ext in [("photo",".jpg"),("animation",".gif")]:
                fixture=Path(tmp)/("fixture"+ext)
                args=["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=green:s=64x48:r=10","-threads","1"]
                args += ["-frames:v","1"] if kind=="photo" else ["-t","0.4"]
                subprocess.run(args+[str(fixture)],check=True)
                raw=fixture.read_bytes()
                item={"title":"File:fixture"+ext,"category":"03_Scales","sha1":hashlib.sha1(raw).hexdigest(),"size":len(raw),"kind":kind,"extension":ext,
                      "author":"Fixture","license":"CC BY-SA 3.0","license_url":"https://creativecommons.org/licenses/by-sa/3.0","source":"fixture","url":"fixture"}
                with patch.multiple(d,BASE=base,GUITAR_ROOT=Path(tmp)/"guitar",HISTORY=base/"history.txt"), patch.object(d,"commons_request",side_effect=AssertionError("no network")):
                    original=d.commons_original_path(item);original.parent.mkdir(parents=True,exist_ok=True);original.write_bytes(raw)
                    self.assertEqual(d.commons_convert(item),"SUCCESS")
                    out=d.commons_mp4_path(item)
                    self.assertTrue(d.mp4_valid(out,item))
                    probe=subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=codec_name","-of","csv=p=0",str(out)],capture_output=True,text=True,check=True)
                    self.assertEqual(probe.stdout.strip(),"")
                    self.assertIn("silent",out.with_suffix(".txt").read_text())

if __name__=="__main__": unittest.main()
