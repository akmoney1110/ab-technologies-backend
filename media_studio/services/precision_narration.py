"""Precision narration for Lesson Factory only. No changes to publication or music."""
import array
from difflib import SequenceMatcher
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import uuid
import wave

MODE = "precision-word-v4"
RATE = 48000
MIN_TEMPO = .84
MAX_TEMPO = 1.30
RECOVERY_TEMPO = 1.65
MAX_BORROW_SECONDS = .30
FIT_REVISION = "adaptive-1"
MIN_SIMILARITY = .98
MAX_WORD_DRIFT = 1.0
P90_DRIFT = .60
ACTION_DRIFT = .65
MAX_PHRASES = 240
ACTION_WORDS = frozenset("""
click select press type open choose drag drop double right left enter save
delete insert remove copy paste connect disconnect switch turn hold release
scroll start stop run execute move check expand collapse upload download
input output install restart shutdown cpu ram rom gpu usb ip url dns http
https ssd hdd bit byte bytes megabyte gigabyte terabyte motherboard
not no never without cannot zero one two three four five six seven eight nine ten
eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty
hundred thousand million billion minus plus percent
""".split())


def tokens(text):
    text = unicodedata.normalize("NFKC", str(text)).replace("’", "'").replace("'", "")
    # Normalize spelled-out ASCII acronyms, without changing the spoken script.
    text = re.sub(r"(?<!\w)(?:[A-Z]\s+){1,}[A-Z](?!\w)",
                  lambda m: "".join(m.group().split()), text)
    return re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE)


def critical(word):
    return word in ACTION_WORDS or any(char.isdigit() for char in word)


def validate_words(rows, duration):
    if not isinstance(rows, list) or not rows or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Word-level speech evidence is unavailable.")
    result = []
    previous = 0.0
    for row in rows:
        a, z = float(row["start"]), float(row["end"])
        raw = " ".join(str(row["text"]).split())
        if not math.isfinite(a) or not math.isfinite(z) or a < -.05 or z > duration + .20:
            raise ValueError("Word evidence exceeds the source timeline.")
        if not raw:
            continue
        if not tokens(raw):
            if result:
                result[-1]["text"] += raw
            continue
        if a < previous - .16:
            raise ValueError("Overlapping word timestamps require transcription review.")
        a, z = max(0., a, previous), min(duration, z)
        if z <= a:
            # Whisper may estimate a zero-width punctuation/short word. Give
            # a small bounded interval; never silently drop a spoken token.
            z = min(duration, a + .025)
        if z <= a:
            raise ValueError("A spoken word lies outside the video.")
        probability = row.get("probability")
        if probability is not None:
            probability = float(probability)
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                probability = None
        result.append({"start": a, "end": z, "text": raw,
                       "probability": probability})
        previous = z
    if not result:
        raise ValueError("No timed spoken words found.")
    return result


def confirm_source(captions, words):
    """Compare independent decoding passes; disagreement is not silently rewritten."""
    baseline = tokens(" ".join(str(row["text"]) for row in captions))
    precise = tokens(" ".join(row["text"] for row in words))
    if not baseline or not precise:
        raise ValueError("Source transcript is unavailable.")
    match = SequenceMatcher(None, baseline, precise, autojunk=False)
    critical_differences = []
    longest = 0
    for op, a, b, c, d in match.get_opcodes():
        if op != "equal":
            longest = max(longest, b-a, d-c)
            critical_differences += [w for w in baseline[a:b]+precise[c:d] if critical(w)]
    result = {"source_similarity": round(match.ratio(), 4),
              "source_largest_difference": longest,
              "source_critical_differences": critical_differences}
    if match.ratio() < .94 or longest > 4 or critical_differences:
        raise ValueError(
            "Original speech transcription passes disagree "
            f"({match.ratio():.1%}); review source transcription before narration."
        )
    return result


def phrase_plan(words, duration):
    """Group exact words into short, natural, non-overlapping speech windows."""
    cap = min(8.0, max(5.5, duration / 225))
    groups = []
    current = []
    for word in words:
        if current:
            elapsed = current[-1]["end"] - current[0]["start"]
            gap = word["start"] - current[-1]["end"]
            new_duration = word["end"] - current[0]["start"]
            at_action = any(w in ACTION_WORDS for w in tokens(word["text"]))
            natural = bool(re.search(r"[.!?;:]$", current[-1]["text"]))
            if (gap >= .45 or new_duration > cap or
                len(current) >= 18 or
                (natural and elapsed >= 1.4 and len(current) >= 3) or
                (at_action and elapsed >= 2.0 and len(current) >= 4 and gap >= .03)):
                groups.append(current)
                current = []
        current.append(word)
    if current:
        groups.append(current)
    if not 1 <= len(groups) <= MAX_PHRASES:
        raise ValueError("Precision narration exceeds 240 speech windows. Split the source video into shorter lessons.")
    segments = []
    for i, group in enumerate(groups):
        start = max(0., group[0]["start"] - .035)
        if segments:
            start = max(start, segments[-1]["end"])
        next_start = groups[i+1][0]["start"] if i+1 < len(groups) else duration
        end = min(duration, group[-1]["end"] + .075, next_start)
        if end <= start:
            raise ValueError("Precision phrase has no usable speech window.")
        segments.append({"start": start, "end": end,
                         "text": " ".join(w["text"] for w in group)})
    if tokens(" ".join(x["text"] for x in segments)) != tokens(" ".join(w["text"] for w in words)):
        raise ValueError("Precision phrase construction changed spoken words.")
    return segments, groups


def timed_tokens(words):
    # Match the same acronym normalization as tokens() while preserving timing.
    result = []
    i = 0
    while i < len(words):
        row = words[i]
        end_index = i+1
        if re.fullmatch(r"[A-Z]", row["text"]):
            while end_index < len(words) and re.fullmatch(r"[A-Z]", words[end_index]["text"]):
                end_index += 1
        if end_index > i+1:
            result.append(("".join(w["text"] for w in words[i:end_index]).casefold(),
                           row["start"], words[end_index-1]["end"]))
        else:
            result.extend((token, row["start"], row["end"]) for token in tokens(row["text"]))
        i = end_index
    return result


def precision_audit(segments, groups, heard_words, *, english):
    """Match actual spoken tokens to source times, not just total clip duration."""
    expected = []
    for index, segment in enumerate(segments, 1):
        if english:
            entries = timed_tokens(groups[index-1])
            if [w[0] for w in entries] != tokens(segment["text"]):
                raise ValueError("Timed source words do not match the locked phrase.")
            expected.extend((word, index, start, end) for word, start, end in entries)
        else:
            expected.extend((word, index, None, None) for word in tokens(segment["text"]))
    heard = timed_tokens(heard_words)
    left, right = [t[0] for t in expected], [t[0] for t in heard]
    if not left or not right:
        raise ValueError("Speech verification returned no words.")
    match = SequenceMatcher(None, left, right, autojunk=False)
    bad = set()
    critical_diff = []
    longest = 0
    drift = []
    rows = {
        i: {"expected_words": 0, "matched_words": 0, "heard_starts": [], "heard_ends": [],
            "drifts": [], "critical_drift": False, "inserted": 0}
        for i in range(1, len(segments)+1)
    }
    for _, index, _, _ in expected:
        rows[index]["expected_words"] += 1
    for op, a, b, c, d in match.get_opcodes():
        if op == "equal":
            for x, y in zip(expected[a:b], heard[c:d]):
                _, index, start, end = x
                row = rows[index]
                row["matched_words"] += 1
                row["heard_starts"].append(y[1])
                row["heard_ends"].append(y[2])
                if english:
                    delta = abs((start+end)/2 - (y[1]+y[2])/2)
                    row["drifts"].append(delta)
                    drift.append(delta)
                    if critical(x[0]) and delta > ACTION_DRIFT:
                        row["critical_drift"] = True
            continue
        longest = max(longest, b-a, d-c)
        # For inserted words, locate the nearest speech window by audio time.
        touched = {entry[1] for entry in expected[a:b]}
        for word in heard[c:d]:
            center = (word[1]+word[2])/2
            nearest = min(range(1, len(segments)+1),
                          key=lambda i: max(segments[i-1]["start"]-center,
                                            center-segments[i-1]["end"], 0.))
            touched.add(nearest)
            rows[nearest]["inserted"] += 1
        bad.update(touched)
        critical_diff.extend(w for w in left[a:b]+right[c:d] if critical(w))

    def p90(values):
        if not values:
            return 999.
        return sorted(values)[max(0, math.ceil(len(values)*.9)-1)]
    timing_bad = set()
    for index, row in rows.items():
        segment = segments[index-1]
        if not row["heard_starts"]:
            timing_bad.add(index)
            continue
        # For translation we verify speech placement and the locked English
        # translation text, not one-to-one source-language word timings.
        if (abs(min(row["heard_starts"])-segment["start"]) > .65 or
            abs(max(row["heard_ends"])-segment["end"]) > .70):
            timing_bad.add(index)
        if english and (p90(row["drifts"]) > P90_DRIFT or
                        max(row["drifts"], default=999.) > MAX_WORD_DRIFT or
                        row["critical_drift"]):
            timing_bad.add(index)
    # At most small noncritical ASR disagreements may pass; no missing phrases,
    # multiword errors, critical instruction/numeric differences or timing faults.
    weak = {
        i for i, row in rows.items()
        if (row["matched_words"] / max(1, row["expected_words"]) < .90
            or row["matched_words"] == 0 or row["inserted"] > 1)
    }
    passed = (
        match.ratio() >= MIN_SIMILARITY and longest <= 1 and
        not critical_diff and not timing_bad and not weak
    )
    return {
        "method": "word_timestamp_and_phrase_alignment_v4",
        "passed": passed,
        "similarity": round(match.ratio(), 4),
        "expected_words": len(left), "heard_words": len(right),
        "largest_difference": longest,
        "critical_word_differences": critical_diff,
        "failed_phrases": sorted(bad | timing_bad | weak),
        "timing_failed_phrases": sorted(timing_bad),
        "uncovered_windows": [i for i,r in rows.items() if not r["matched_words"]],
        "word_timing_p90_seconds": round(p90(drift), 3) if english else None,
        "word_timing_max_seconds": round(max(drift, default=999.), 3) if english else None,
        "translation_requires_review": not english,
    }


def _settings_and_worker(job):
    from django.conf import settings
    base = Path(__file__).resolve().parents[2]
    python = Path(getattr(settings, "MEDIA_STUDIO_TRANSCRIPTION_PYTHON",
                          base / ".media-transcription-venv/bin/python"))
    original = base / "media_studio/engines/transcription_worker.py"
    wrapper = base / "media_studio/engines/precision_word_worker.py"
    model = getattr(job, "model_name", None)
    if not python.is_file() or not original.is_file() or not wrapper.is_file() or not model:
        raise ValueError("Precision word transcription engine unavailable.")
    return python, original, wrapper, str(model)


def _recognize(audio, job, language, folder, ffmpeg):
    python, original, wrapper, model = _settings_and_worker(job)
    with tempfile.TemporaryDirectory(dir=folder, prefix="precision-asr-") as temporary:
        temp = Path(temporary)
        wav, result = temp/"speech.wav", temp/"words.json"
        ffmpeg("-i", audio, "-vn", "-ac", 1, "-ar", 16000, "-c:a", "pcm_s16le", wav)
        cmd = [str(python), str(wrapper), str(original), str(wav), str(result), "--model", model]
        if language:
            cmd += ["--language", language]
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=10000)
        if run.returncode or not result.is_file() or result.stat().st_size > 50*1024*1024:
            raise ValueError("Local precision word transcription failed. Check the worker; no video was published.")
        return json.loads(result.read_text())


def prepare_source(source_path, source_hash, job, duration, language, *,
                   root, ffmpeg, atomic_json, report):
    # Only a new private evidence cache; no changes to the existing transcription job.
    _, _, _, model = _settings_and_worker(job)
    key = hashlib.sha256(json.dumps([MODE, source_hash, model, language],
                                    separators=(",", ":")).encode()).hexdigest()
    folder = Path(root)/"lesson_factory_precision"/key
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    path = folder/"source-words.json"
    if path.is_file():
        data = json.loads(path.read_text())
        if data.get("mode") != MODE or data.get("source_sha256") != source_hash or data.get("model") != model or data.get("language") != language:
            raise ValueError("Precision source evidence cache mismatch.")
    else:
        report(18, "Aligning the original speech at word level")
        raw = _recognize(source_path, job, language, folder, ffmpeg)
        data = {"mode": MODE, "source_sha256": source_hash,
                "model": model, "language": language, "words": raw.get("words")}
        atomic_json(path, data)
    words = validate_words(data["words"], duration)
    corroboration = confirm_source(job.captions, words)
    segments, groups = phrase_plan(words, duration)
    atomic_json(folder/"source-precision-plan.json",
                {"segments": segments, "words": words, "source_audit": corroboration})
    return segments, groups, corroboration


def read_pcm(path):
    with wave.open(str(path), "rb") as stream:
        if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (1,2,RATE):
            raise ValueError("Unexpected precision narration PCM format.")
        if stream.getnframes() > RATE*120:
            raise ValueError("Narration phrase is abnormally long.")
        raw = stream.readframes(stream.getnframes())
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def pcm_bytes(samples):
    if sys.byteorder == "little":
        return samples.tobytes()
    clone = array.array("h", samples)
    clone.byteswap()
    return clone.tobytes()


def write_pcm(path, samples):
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1); stream.setsampwidth(2); stream.setframerate(RATE)
        stream.writeframes(pcm_bytes(samples))


class FitError(ValueError):
    pass


def trim_silent_edges(samples):
    """Remove only very quiet outer padding, retaining a 45ms speech guard."""
    if not samples:
        raise FitError("Empty synthesized speech.")
    peak = max(abs(s) for s in samples)
    if peak < 100:
        raise FitError("Synthesized speech is effectively silent.")
    threshold = max(16, int(peak*.004))
    block = RATE//100
    active = [
        i for i in range(0,len(samples),block)
        if max(abs(s) for s in samples[i:i+block]) > threshold
    ]
    if not active:
        raise FitError("No audible synthesized speech.")
    guard = round(.045*RATE)
    start = max(0,active[0]-guard)
    end = min(len(samples),active[-1]+block+guard)
    return samples[start:end]


def compact_silent_pauses(samples):
    """Shorten only sustained near-silence, retaining both speech edges.

    Normal fits do not invoke this. Preserve at least 140ms of each quiet
    internal pause; the original word verification still gates the result.
    """
    peak = max(abs(s) for s in samples)
    threshold = max(16, int(peak*.004))
    step = RATE//100
    minimum = round(.26*RATE)
    keep = round(.14*RATE)
    out = array.array("h")
    cursor = 0
    quiet = None
    for i in range(0, len(samples), step):
        block = samples[i:i+step]
        if len(block)==step and max(abs(s) for s in block)<=threshold:
            if quiet is None:
                quiet=i
        elif quiet is not None:
            if quiet>0 and i-quiet>=minimum:
                middle=quiet+keep//2
                out.extend(samples[cursor:middle])
                cursor=i-(keep-keep//2)
            quiet=None
    out.extend(samples[cursor:])
    return out


def _fit_samples(samples, slot_frames, folder, ffmpeg, *, max_tempo):
    if slot_frames <= 0 or not samples:
        raise FitError("No usable narration speech window.")
    with tempfile.TemporaryDirectory(dir=folder, prefix="precision-fit-") as temp:
        temp = Path(temp)
        trimmed, fitted = temp/"trimmed.wav", temp/"fit.wav"
        write_pcm(trimmed, samples)
        target = max(1, slot_frames-round(.025*RATE))
        tempo = max(MIN_TEMPO,len(samples)/target)
        if tempo > max_tempo:
            raise FitError(f"Exact speech is too long for its word window "
                           f"(speech {len(samples)/RATE:.2f}s, window {slot_frames/RATE:.2f}s, "
                           f"required tempo {tempo:.2f}x, limit {max_tempo:.2f}x).")
        for _ in range(3):
            ffmpeg("-i", trimmed, "-vn", "-af", f"atempo={tempo:.8f}",
                   "-ac", 1, "-ar", RATE, "-c:a", "pcm_s16le", fitted)
            out = read_pcm(fitted)
            if not out:
                raise FitError("Empty fitted narration.")
            if len(out) <= slot_frames:
                return out, tempo
            excess = out[slot_frames:]
            threshold = max(16, int(max(abs(v) for v in out)*.004))
            if len(excess) <= round(.04*RATE) and max(abs(v) for v in excess) <= threshold:
                return out[:slot_frames], tempo
            tempo *= len(out)/slot_frames*1.015
            if tempo > max_tempo:
                break
        raise FitError("Exact speech does not fit without cutting or excessive speed.")


def _decode_samples(raw_audio, folder, ffmpeg, probe):
    duration = float(probe(raw_audio)["duration"])
    if not math.isfinite(duration) or not 0 < duration <= 120:
        raise FitError("Abnormal synthesized phrase duration.")
    with tempfile.TemporaryDirectory(dir=folder, prefix="precision-decode-") as temp:
        pcm=Path(temp)/"raw.wav"
        ffmpeg("-i", raw_audio, "-vn", "-ac", 1, "-ar", RATE, "-c:a", "pcm_s16le", pcm)
        return trim_silent_edges(read_pcm(pcm))


def fitted_pcm(raw_audio, slot_frames, folder, ffmpeg, probe):
    """Retain the original conservative fitter for ordinary phrases."""
    samples = _decode_samples(raw_audio, folder, ffmpeg, probe)
    out, _ = _fit_samples(samples, slot_frames, folder, ffmpeg, max_tempo=MAX_TEMPO)
    return out


def adaptive_window(segments, index, total):
    """Partition free gaps between neighbours so recovery cannot overlap audio."""
    row=segments[index]
    start=round(row["start"]*RATE)
    end=min(total,round(row["end"]*RATE))
    previous=round(segments[index-1]["end"]*RATE) if index else 0
    following=round(segments[index+1]["start"]*RATE) if index+1<len(segments) else total
    if not 0<=previous<=start<end<=following<=total:
        raise ValueError("Invalid precision phrase timing.")
    borrow=round(MAX_BORROW_SECONDS*RATE)
    return start,end,max(previous+(start-previous)//2,start-borrow),min(end+(following-end)//2,end+borrow)


def fit_adaptive(raw_audio, segments, index, total, folder, ffmpeg, probe):
    """Try ordinary timing first, then limited silent-gap and tempo recovery.

    Never modify the source text, substitute the original voice, cut audible
    tails, shift picture timing or take time assigned to any other phrase.
    """
    start,end,earliest,latest=adaptive_window(segments,index,total)
    samples=_decode_samples(raw_audio,folder,ffmpeg,probe)
    compact=compact_silent_pauses(samples)
    normal=(start,end)
    expanded=(earliest,latest)
    choices=[(normal,samples,MAX_TEMPO,"normal")]
    if len(compact)<len(samples):
        choices.append((normal,compact,MAX_TEMPO,"shortened_silent_pauses"))
    if expanded!=normal:
        choices.append((expanded,samples,MAX_TEMPO,"shared_silent_gap"))
        if len(compact)<len(samples):
            choices.append((expanded,compact,MAX_TEMPO,"gap_and_silent_pauses"))
    choices.append((normal,compact,RECOVERY_TEMPO,"bounded_tempo"))
    if expanded!=normal:
        choices.append((expanded,compact,RECOVERY_TEMPO,"gap_and_bounded_tempo"))
    last=None
    for (a,z),audio,limit,method in choices:
        if a==z:
            continue
        try:
            out,tempo=_fit_samples(audio,z-a,folder,ffmpeg,max_tempo=limit)
            # Centre any borrowed time around the original interval as much as
            # possible. The unused part of the enlarged window stays silent.
            actual_start=min(max(start,a),z-len(out))
            actual_end=actual_start+len(out)
            return actual_start,actual_end,out,{"method":method,"tempo":round(tempo,3),
                         "original_window_seconds":round((end-start)/RATE,3),
                         "speech_seconds":round(len(samples)/RATE,3),
                         "fitted_seconds":round(len(out)/RATE,3),
                         "borrowed_before_seconds":round(max(0,start-actual_start)/RATE,3),
                         "borrowed_after_seconds":round(max(0,actual_end-end)/RATE,3)}
        except FitError as error:
            last=error
    raise FitError(f"Exact speech cannot fit after adaptive recovery: {last}")


class RetryBudget:
    def __init__(self, count):
        self.maximum = min(12, max(2, math.ceil(count*.20)))
        self.used = set()
    def permit(self, index):
        if index in self.used or len(self.used) >= self.maximum:
            return False
        self.used.add(index)
        return True


def quarantine_clip(folder, index):
    """Keep failed TTS cache files for private review; never touch source or published assets."""
    folder = Path(folder)
    rejected = folder/"rejected-precision-clips"
    rejected.mkdir(mode=0o700, exist_ok=True)
    for path in folder.glob(f"speech-{index:04d}-*.m4a"):
        if path.is_file() and not path.is_symlink():
            os.replace(path, rejected/(uuid.uuid4().hex+"-"+path.name))


def render_track(segments, duration, folder, report, *,
                 tts_cached, ffmpeg, probe, budget):
    track = Path(folder)/"academy-narration.wav"
    temporary = track.with_name(".precision-working-"+uuid.uuid4().hex+".wav")
    total = round(duration*RATE)
    cursor = 0
    zeros = b"\0"*(RATE*2)
    def silence(out, count):
        while count:
            n = min(count,RATE); out.writeframesraw(zeros[:n*2]); count -= n
    try:
        with wave.open(str(temporary), "wb") as out:
            out.setnchannels(1);out.setsampwidth(2);out.setframerate(RATE)
            for i, segment in enumerate(segments,1):
                start = round(segment["start"]*RATE)
                end = min(total,round(segment["end"]*RATE))
                if end <= start:
                    raise ValueError("Invalid precision phrase timing.")
                while True:
                    audio = tts_cached(folder,i,segment["text"])
                    try:
                        actual_start,actual_end,samples,fit = fit_adaptive(
                            audio,segments,i-1,total,folder,ffmpeg,probe)
                        break
                    except FitError as error:
                        if not budget.permit(i):
                            raise ValueError(f"Precision narration phrase {i}: {error} Review the source speech; no words were cut or rewritten.") from error
                        quarantine_clip(folder,i)
                        report(30+round(38*(i-1)/len(segments)),
                               f"Retrying exact narration phrase {i}")
                if actual_start < cursor or actual_end>total or actual_end-actual_start!=len(samples):
                    raise ValueError("Adaptive narration would overlap adjacent speech.")
                silence(out,actual_start-cursor)
                out.writeframesraw(pcm_bytes(samples))
                cursor=actual_end
                if fit["method"]!="normal":
                    report(30+round(38*(i-1)/len(segments)),
                           f"Recovered phrase {i} timing ({fit['tempo']:.2f}x)")
                report(30+round(38*i/len(segments)),f"Precision narration {i}/{len(segments)}")
            silence(out,total-cursor)
        os.chmod(temporary,0o600)
        os.replace(temporary,track)
        return track
    finally:
        temporary.unlink(missing_ok=True)


def render_verified(segments, groups, source_audit, duration, job, folder, report, *,
                    language, tts_cached, ffmpeg, probe, atomic_json, card_seconds):
    budget = RetryBudget(len(segments))
    for attempt in range(2):
        track = render_track(segments,duration,folder,report if attempt==0 else lambda pct,msg: report(max(69,pct),msg),
                             tts_cached=tts_cached,ffmpeg=ffmpeg,probe=probe,budget=budget)
        report(69,"Checking precise word timing and spoken instructions")
        data = _recognize(track,job,"en",folder,ffmpeg)
        heard = validate_words(data.get("words"),duration)
        audit = precision_audit(segments,groups,heard,english=language=="en")
        audit.update(source_audit)
        audit["fit_revision"] = FIT_REVISION
        audit["opening_offset_seconds"] = card_seconds
        audit["retried_phrases"] = sorted(budget.used)
        atomic_json(Path(folder)/"narration-verification.json",
                    {"summary":audit,"expected":segments,"source_word_groups":groups,
                     "heard":data.get("captions"),"heard_words":heard})
        if audit["passed"]:
            return track,audit
        failed = audit["failed_phrases"]
        if attempt==0 and failed and len(failed)<=budget.maximum-len(budget.used) and not set(failed)&budget.used:
            for index in failed:
                budget.permit(index);quarantine_clip(folder,index)
            report(69,f"Correcting {len(failed)} individually identified narration phrases")
            continue
        raise ValueError(
            f"Precision narration verification requires review (word match {audit['similarity']:.1%}, "
            f"timing flags {len(audit['timing_failed_phrases'])}, affected phrases {len(failed)}). "
            "No words were silently rewritten and no new video was published."
        )
    raise RuntimeError("Precision verification did not complete.")
