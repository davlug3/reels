#!/usr/bin/env python3
"""
Actually "watch" sampled videos inside a GitHub Actions runner:
download (metadata-scale, <=720p, in-runner only — never committed),
extract frames/contact-sheets, detect scene cuts, analyse audio loudness,
and transcribe narration with faster-whisper.

Outputs committed to the repo:
  WATCHING.md                  generated facts report
  watch/metrics.json           structured metrics per video
  watch/transcripts/<id>.txt   timestamped transcript
  watch/contact-sheets/<id>.jpg  frame grid (every ~3s) for visual inspection
Not committed (in-runner / artifact only):
  watch/downloads/ (mp4), watch/frames/, watch/audio/
Sample selection (from data/posts.json + data/page.json):
  newest post, most-viewed post, one mid-post, plus YouTube links found
  on the FB page. FB downloads may fail without FB_COOKIE — failures are
  recorded per-URL and YouTube fallbacks are tried automatically.
"""
import argparse, json, os, re, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

def run(cmd, timeout=600):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr

def probe(path):
    rc, out, _ = run(["ffprobe", "-v", "quiet", "-print_format", "json",
                      "-show_format", "-show_streams", str(path)])
    try: d = json.loads(out)
    except Exception: return {}
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    return {"duration_s": float(d.get("format", {}).get("duration") or 0) or None,
            "width": v.get("width"), "height": v.get("height"),
            "fps": v.get("r_frame_rate"), "video_codec": v.get("codec_name"),
            "audio_codec": a.get("codec_name"), "audio_sample_rate": a.get("sample_rate"),
            "audio_channels": a.get("channels"), "size_bytes": os.path.getsize(path)}

def scene_cuts(path):
    rc, _, err = run(["ffmpeg", "-i", str(path), "-filter:v",
                      "select='gt(scene,0.35)',showinfo", "-f", "null", "-"], timeout=300)
    times = [round(float(x), 2) for x in re.findall(r"pts_time:([0-9.]+)", err)]
    return times

def loudness(path):
    rc, _, err = run(["ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], timeout=300)
    m = re.search(r"mean_volume:\s*([-\d.]+) dB", err); mx = re.search(r"max_volume:\s*([-\d.]+) dB", err)
    return {"mean_db": float(m.group(1)) if m else None, "max_db": float(mx.group(1)) if mx else None}

def download(url, dest_dir, cookie_file=None):
    dest_dir.mkdir(parents=True, exist_ok=True)
    vid = re.search(r"(?:v=|videos/)(\d+|[A-Za-z0-9_-]{6,})", url)
    stem = vid.group(1) if vid else re.sub(r"\W+", "_", url)[:40]
    out_tmpl = str(dest_dir / f"{stem}.%(ext)s")
    cmd = ["yt-dlp", "--no-playlist", "--no-warnings", "-f",
           "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4",
           "-o", out_tmpl]
    if cookie_file: cmd += ["--cookies", cookie_file]
    cmd.append(url)
    rc, out, err = run(cmd, timeout=420)
    files = [p for p in dest_dir.glob(stem + ".*") if p.suffix in (".mp4", ".mkv", ".webm")]
    meta = {"url": url, "yt_dlp_rc": rc, "file": str(files[0]) if files else None,
            "stderr_tail": err[-600:]}
    # best-effort title/uploader
    rc2, out2, _ = run(["yt-dlp", "--dump-json", "--no-playlist", "--skip-download", url], timeout=180)
    try:
        d = json.loads(out2)
        meta.update({"title": d.get("title"), "uploader": d.get("uploader"),
                     "extractor": d.get("extractor"), "view_count": d.get("view_count"),
                     "like_count": d.get("like_count")})
    except Exception: pass
    return meta

def contact_sheet(video, sheet_path):
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    rc, _, err = run(["ffmpeg", "-y", "-i", str(video), "-vf",
                      "fps=1/3,scale=320:-2,tile=4x3:padding=4:margin=4",
                      "-frames:v", "1", str(sheet_path)], timeout=300)
    return sheet_path.exists(), err[-400:]

def frames(video, fdir, every=3):
    fdir.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-i", str(video), "-vf", f"fps=1/{every},scale=360:-2",
         str(fdir / "f%03d.jpg")], timeout=300)
    return sorted(str(p) for p in fdir.glob("*.jpg"))

def transcribe(wav_path, model):
    # openai-whisper model
    result = model.transcribe(str(wav_path), language="en", fp16=False)
    rows = [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
            for s in result.get("segments", [])]
    words = sum(len(r["text"].split()) for r in rows)
    speech_s = sum(r["end"] - r["start"] for r in rows)
    pauses = [round(rows[i+1]["start"] - rows[i]["end"], 2) for i in range(len(rows)-1)
              if rows[i+1]["start"] > rows[i]["end"]]
    return {"language": result.get("language"),
            "duration_s": None,
            "segments": rows, "word_count": words,
            "words_per_minute_of_speech": round(words / (speech_s/60), 1) if speech_s else None,
            "median_pause_s": sorted(pauses)[len(pauses)//2] if pauses else None,
            "pause_count": len(pauses)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="WATCHING.md")
    ap.add_argument("--samples", default="newest,most_viewed,mid,youtube")
    ap.add_argument("--whisper-model", default="base.en")
    args = ap.parse_args()

    posts = json.loads(Path(args.data, "posts.json").read_text()) if Path(args.data, "posts.json").exists() else []
    page = json.loads(Path(args.data, "page.json").read_text()) if Path(args.data, "page.json").exists() else {}
    urls = []  # (label, url)
    if posts:
        newest = max(posts, key=lambda p: p.get("timestamp") or 0)
        urls.append(("newest FB post", newest["url"]))
        top = max(posts, key=lambda p: p.get("view_count") or 0)
        if top["url"] != newest["url"]: urls.append(("most-viewed FB post", top["url"]))
        mid = sorted(posts, key=lambda p: p.get("play_count") or 0)[len(posts)//2]
        if mid["url"] not in [u for _, u in urls]: urls.append(("mid-tier FB post", mid["url"]))
    if "youtube" in args.samples:
        for link in page.get("public_links", []):
            if "youtube.com/watch" in link: urls.append(("YouTube link from FB page", link))
    # dedupe preserve order, cap 5
    seen, todo = set(), []
    for label, u in urls:
        if u not in seen: seen.add(u); todo.append((label, u))
    todo = todo[:5]
    print("Samples:", todo)

    if not shutil.which("yt-dlp"): sys.exit("yt-dlp missing"); 
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg missing")
    cookie_file = "cookies.txt" if Path("cookies.txt").exists() else None

    dl = Path("watch/downloads"); sheets = Path("watch/contact-sheets"); trdir = Path("watch/transcripts")
    adir = Path("watch/audio"); fdir_root = Path("watch/frames")
    for d in (sheets, trdir, adir): d.mkdir(parents=True, exist_ok=True)

    try:
        import whisper as openai_whisper
        model = openai_whisper.load_model(args.whisper_model.replace(".en", "") if args.whisper_model.endswith(".en") else args.whisper_model)
        print(f"OpenAI Whisper model {args.whisper_model} loaded")
    except Exception as e:
        print(f"Whisper unavailable: {e}"); model = None

    results = []
    for label, url in todo:
        print(f"\n=== {label}: {url}")
        meta = download(url, dl, cookie_file=cookie_file)
        rec = {"label": label, **meta}
        if not meta.get("file"):
            print("  DOWNLOAD FAILED"); results.append(rec); continue
        video = Path(meta["file"]); stem = video.stem
        rec["probe"] = probe(video)
        rec["scene_cuts_s"] = scene_cuts(video)
        rec["cut_count"] = len(rec["scene_cuts_s"])
        ok, err = contact_sheet(video, sheets / f"{stem}.jpg")
        rec["contact_sheet"] = f"watch/contact-sheets/{stem}.jpg" if ok else None
        rec["frame_files"] = frames(video, fdir_root / stem)
        wav = adir / f"{stem}.wav"
        run(["ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", str(wav)], timeout=300)
        if wav.exists():
            rec["loudness"] = loudness(wav)
            if model:
                try:
                    tr = transcribe(wav, model); rec["transcription"] = tr
                    (trdir / f"{stem}.txt").write_text(
                        f"# {label} — {url}\n# title: {meta.get('title')}\n\n" +
                        "\n".join(f"[{r['start']:6.2f} -> {r['end']:6.2f}] {r['text']}" for r in tr["segments"]))
                except Exception as e:
                    rec["transcription_error"] = f"{type(e).__name__}: {e}"
        results.append(rec)
        print("  ", {k: rec.get(k) for k in ("probe", "cut_count")},
              "transcript:", (rec.get("transcription") or {}).get("word_count"), "words")

    out = {"generated_at": datetime.now(timezone.utc).isoformat(), "samples": results}
    Path("watch").mkdir(exist_ok=True)
    Path("watch/metrics.json").write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str))

    L = [f"# Actually watching sampled videos\n",
         f"_Generated {out['generated_at']} in GitHub Actions by `scripts/watch.py`. "
         "Videos downloaded in-runner only (<=720p) and NOT committed; frames/transcripts/metrics below are committed. "
         "Frame grids: `watch/contact-sheets/`. Full transcripts: `watch/transcripts/`._\n"]
    for r in results:
        L.append(f"## {r['label']}: {r.get('title') or r['url']}\n")
        L.append(f"- URL: {r['url']} · extractor: {r.get('extractor')} · uploader: {r.get('uploader')}")
        if not r.get("file"):
            L.append(f"- ⚠️ Download failed via yt-dlp (rc={r.get('yt_dlp_rc')}). Tail: `{str(r.get('stderr_tail'))[-300:]}`")
            continue
        L.append(f"- File (in-runner): {r.get('probe')}")
        L.append(f"- Scene cuts (ffmpeg scene>0.35): {r.get('cut_count')} at {r.get('scene_cuts_s')}s")
        L.append(f"- Audio loudness: {r.get('loudness')}")
        L.append(f"- Contact sheet: {r.get('contact_sheet')} · frames extracted: {len(r.get('frame_files') or [])}")
        tr = r.get("transcription")
        if tr:
            L.append(f"- Transcript: {tr['word_count']} words, {tr.get('words_per_minute_of_speech')} wpm of speech, "
                     f"median pause {tr.get('median_pause_s')}s ({tr.get('pause_count')} pauses), language {tr.get('language')}")
            for s in tr["segments"][:30]: L.append(f"  - [{s['start']:.1f}->{s['end']:.1f}] {s['text']}")
        elif r.get("transcription_error"): L.append(f"- Transcription error: {r['transcription_error']}")
        else: L.append("- Transcription: unavailable (no audio or whisper failed)")
        L.append("")
    L.append("## Reading the frames/audio (agent inspection)\n")
    L.append("See README.md → “Actually watched” for the frame-by-frame visual/audio findings from this run "
             "(contact sheets above are the exact frames inspected). Metrics here are machine-measured; "
             "production-style conclusions are labeled inference there.\n")
    Path(args.out).write_text("\n".join(L))
    ok = sum(1 for r in results if r.get("file"))
    print(f"DONE downloaded {ok}/{len(results)} -> {args.out}")

if __name__ == "__main__": main()
