import array
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch
from media_studio.services import precision_narration as n

def ffmpeg(*args):
    subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-y",*map(str,args)],check=True,timeout=30)

def probe(path):
    return {"duration":float(subprocess.check_output(
        ["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)],text=True))}

def sample(text,start=0.4,step=.32):
    return [{"text":w,"start":start+i*step,"end":start+(i+1)*step-.04} for i,w in enumerate(text.split())]

class PrecisionTests(unittest.TestCase):
    def setUp(self):
        self.words=n.validate_words(sample("Open the application and click the save button.")+
            sample("Now select the file and press enter.",4.4),8.0)
        self.segments,self.groups=n.phrase_plan(self.words,8.0)

    def test_words_preserved_and_pause(self):
        self.assertEqual(n.tokens(" ".join(w["text"] for w in self.words)),
                         n.tokens(" ".join(s["text"] for s in self.segments)))
        self.assertEqual(len(self.segments),2)
        self.assertGreater(self.segments[1]["start"]-self.segments[0]["end"],1)
        self.assertGreater(n.confirm_source([{"text":" ".join(w["text"] for w in self.words)}],self.words)["source_similarity"],.999)
        with self.assertRaises(ValueError):
            n.confirm_source([{"text":"Open the application and click the delete button. Now select the file and press enter."}],self.words)

    def test_word_match_and_timing(self):
        good=n.precision_audit(self.segments,self.groups,self.words,english=True)
        self.assertTrue(good["passed"],good)
        shifted=[{**w,"start":w["start"]+1.2,"end":w["end"]+1.2} for w in self.words]
        bad=n.precision_audit(self.segments,self.groups,shifted,english=True)
        self.assertFalse(bad["passed"]); self.assertTrue(bad["timing_failed_phrases"])
        changed=[{**w,"text":"delete" if w["text"]=="save" else w["text"]} for w in self.words]
        bad=n.precision_audit(self.segments,self.groups,changed,english=True)
        self.assertFalse(bad["passed"]); self.assertIn("save",bad["critical_word_differences"])
        self.assertFalse(n.precision_audit(self.segments,self.groups,self.words[8:],english=True)["passed"])
        translated=n.precision_audit(self.segments,self.groups,self.words,english=False)
        self.assertTrue(translated["passed"]); self.assertTrue(translated["translation_requires_review"])

    def test_bad_source_timing(self):
        with self.assertRaises(ValueError):
            n.validate_words([{"text":"hi","start":1,"end":2},{"text":"again","start":1,"end":3}],5)

    def test_quarantine_and_limits(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            keep=folder/"speech-0002-abcd.m4a"; keep.touch()
            reject=folder/"speech-0001-abcd.m4a"; reject.touch()
            n.quarantine_clip(folder,1)
            self.assertTrue(keep.is_file()); self.assertFalse(reject.exists())
            self.assertEqual(len(list((folder/"rejected-precision-clips").iterdir())),1)
            budget=n.RetryBudget(100)
            self.assertTrue(budget.permit(1));self.assertFalse(budget.permit(1))
            for i in range(2,13): self.assertTrue(budget.permit(i))
            self.assertFalse(budget.permit(13))

    def test_ffmpeg_fits_and_exact_picture_length(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            raw=folder/"raw.wav"
            sound=array.array("h",[0]*round(.10*n.RATE))
            sound.extend(round(5000*math.sin(i*.053)) for i in range(round(.82*n.RATE)))
            sound.extend([0]*round(.12*n.RATE))
            n.write_pcm(raw,sound)
            for slot in (.82,1.05):
                fitted=n.fitted_pcm(raw,round(slot*n.RATE),folder,ffmpeg,probe)
                self.assertLessEqual(len(fitted),round(slot*n.RATE))
                self.assertGreater(len(fitted),round(slot*n.RATE*.8))
            with self.assertRaises(n.FitError):
                n.fitted_pcm(raw,round(.35*n.RATE),folder,ffmpeg,probe)
            seg=[{"start":0.5,"end":1.55,"text":"hello"},{"start":2.25,"end":3.30,"text":"again"}]
            track=n.render_track(seg,4,folder,lambda *_:None,tts_cached=lambda *_:raw,
                                 ffmpeg=ffmpeg,probe=probe,budget=n.RetryBudget(2))
            with wave.open(str(track)) as r:
                self.assertEqual(r.getnframes(),4*n.RATE)
            audio=n.read_pcm(track)
            self.assertFalse(any(audio[:round(.5*n.RATE)]))
            self.assertFalse(any(audio[round(1.55*n.RATE):round(2.25*n.RATE)]))
            self.assertFalse(any(audio[round(3.3*n.RATE):]))

    def test_selective_retry(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)
            failed=[{**w,"text":"delete" if w["text"]=="save" else w["text"]} for w in self.words]
            with patch.object(n,"render_track",return_value=folder/"track.wav") as render, \
                 patch.object(n,"_recognize",side_effect=[{"words":failed},{"words":self.words}]), \
                 patch.object(n,"quarantine_clip") as quarantine:
                _,audit=n.render_verified(self.segments,self.groups,{},8,None,folder,lambda *_:None,
                    language="en",tts_cached=None,ffmpeg=None,probe=None,
                    atomic_json=lambda p,x:p.write_text(json.dumps(x)),card_seconds=5)
                self.assertTrue(audit["passed"]);self.assertEqual(render.call_count,2)
                self.assertEqual(audit["retried_phrases"],[1]);quarantine.assert_called_once_with(folder,1)

    def test_worker_adapter_preserves_existing_caption_output(self):
        worker=Path(__file__).resolve().parents[1]/"engines/precision_word_worker.py"
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"faster_whisper.py").write_text("""
from types import SimpleNamespace as S
class WhisperModel:
    def transcribe(self, audio, language=None, beam_size=5, word_timestamps=False):
        assert word_timestamps and beam_size==7 and language=='en'
        return iter([S(words=[S(word=' hello',start=.1,end=.4,probability=.98)])]),None
""")
            (root/"legacy.py").write_text("""
import sys,json
from faster_whisper import WhisperModel
segments,_=WhisperModel().transcribe(sys.argv[1],language='en',beam_size=7)
list(segments)
with open(sys.argv[2],'w') as f: json.dump({'captions':[{'text':'hello'}]},f)
sys.exit(0)
""")
            out=root/"out.json"
            import os
            subprocess.run([sys.executable,str(worker),str(root/"legacy.py"),str(root/"a.wav"),
                            str(out),"--model","base","--language","en"],check=True,
                           env=dict(os.environ,PYTHONPATH=str(root)))
            data=json.loads(out.read_text())
            self.assertEqual(data["captions"],[{"text":"hello"}])
            self.assertEqual(data["words"][0]["text"]," hello")

if __name__=="__main__":
    unittest.main()
