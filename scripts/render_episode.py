#!/usr/bin/env python3
"""
Render an original blocky/low-poly-style animated episode (format recreation,
not a copy of any creator's assets or scripts) from episodes/*.json.

Pipeline (designed for GitHub Actions ubuntu runners):
  dialogue lines -> edge-tts (fallback gTTS -> espeak -> silent)
  -> PIL frames (pseudo-3D block characters, role-chip captions with
     keyword highlighting, watermark, title card)
  -> ffmpeg mp4 (540x960, 15fps) + contact sheet + captions.txt

Usage:
  python scripts/render_episode.py --spec episodes/thermostat_war.json \
      --out recreated/episode1.mp4 --workdir work/ep1
Local preview: add --tts none --preview-seconds 6
"""
import argparse, asyncio, json, math, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

W, H, FPS = 540, 960, 15
NAVY = (18, 34, 56); YELLOW = (255, 201, 40); WHITE = (245, 247, 250)

# ---------- fonts ----------
_FONT_CACHE = {}
def font(px):
    px = int(px)
    if px in _FONT_CACHE: return _FONT_CACHE[px]
    from PIL import ImageFont
    cands = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
             "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"]
    for base in ("/usr/share/fonts", "/data/data/com.termux/files/usr/share/fonts"):
        if Path(base).exists():
            for p in Path(base).rglob("DejaVuSans-Bold.ttf"): cands.insert(0, str(p)); break
    f = None
    for c in dict.fromkeys(cands):
        try: f = ImageFont.truetype(c, px); break
        except Exception: continue
    if f is None:
        from PIL import ImageFont as IF; f = IF.load_default()
    _FONT_CACHE[px] = f; return f

def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)

def rr(d, box, r, fill):
    d.rounded_rectangle(box, radius=r, fill=fill)

# ---------- characters (pseudo-3D block heads) ----------
def draw_head(d, x, y, w, h, char, mood, speaking, t, seed=0):
    skin, hair = char["skin"], char["hair"]
    depth_x, depth_y = w * 0.16, -h * 0.14
    # side + top faces (3D cubeassistant effect)
    d.polygon([(x+w, y), (x+w+depth_x, y+depth_y), (x+w+depth_x, y+h+depth_y), (x+w, y+h)], fill=shade(skin, 0.78))
    d.polygon([(x, y), (x+depth_x, y+depth_y), (x+w+depth_x, y+depth_y), (x+w, y)], fill=shade(skin, 1.12))
    # front face
    d.rectangle([x, y, x+w, y+h], fill=skin, outline=shade(skin, 0.75), width=2)
    # hair (also covers the top face so the cube reads as hair on top)
    st = char.get("hair_style", "flat"); hh = h * 0.24
    if st != "curly":
        d.polygon([(x, y), (x+depth_x, y+depth_y), (x+w+depth_x, y+depth_y), (x+w, y)], fill=hair)
    if st == "bun":
        d.rectangle([x, y, x+w, y+hh], fill=hair)
        d.ellipse([x+w*0.55, y-h*0.28, x+w*0.85, y+h*0.02], fill=hair)
    elif st == "curly":
        for i in range(5):
            cx = x + w*(0.1 + i*0.2); d.ellipse([cx-w*0.11, y-h*0.06, cx+w*0.11, y+h*0.22], fill=hair)
        d.rectangle([x, y+h*0.08, x+w, y+hh], fill=hair)
    elif st == "side":
        d.polygon([(x, y), (x+w, y), (x+w, y+hh*0.8), (x, y+hh*1.15)], fill=hair)
    else:
        d.rectangle([x, y, x+w, y+hh], fill=hair)
        d.rectangle([x, y+hh, x+w*0.3, y+hh+h*0.1], fill=hair)
    if char.get("glasses"):
        for ex in (x+w*0.3, x+w*0.68):
            d.rectangle([ex-w*0.11, y+h*0.36, ex+w*0.11, y+h*0.52], outline=(30,30,34), width=max(2, int(w*0.03)))
    # eyes
    blink = ((t + seed) % 3.2) < 0.12
    for ex in (x+w*0.3, x+w*0.68):
        if blink:
            d.line([ex-w*0.08, y+h*0.44, ex+w*0.08, y+h*0.44], fill=(30,30,34), width=max(2, int(w*0.03)))
        else:
            d.rectangle([ex-w*0.09, y+h*0.38, ex+w*0.09, y+h*0.52], fill=WHITE)
            d.rectangle([ex-w*0.035, y+h*0.43, ex+w*0.035, y+h*0.51], fill=(24,24,28))
    # brows by mood
    by = y+h*0.32
    for ex, sgn in ((x+w*0.3, -1), (x+w*0.68, 1)):
        if mood == "angry": d.line([ex-w*0.1, by-h*0.04*sgn*-1, ex+w*0.1, by+h*0.05], fill=hair, width=max(2, int(w*0.035)))
        elif mood == "deadpan": d.line([ex-w*0.1, by, ex+w*0.1, by], fill=hair, width=max(2, int(w*0.03)))
        else: d.line([ex-w*0.1, by-h*0.02, ex+w*0.1, by-h*0.02], fill=hair, width=max(2, int(w*0.03)))
    # mouth
    mx, my = x+w*0.5, y+h*0.72
    if speaking:
        mh = h*(0.05 + 0.045*abs(math.sin(t*11 + seed)))
        rr(d, [mx-w*0.13, my-mh/2, mx+w*0.13, my+mh/2], int(mh*0.4), (96, 44, 40))
    elif mood == "grimace":
        d.line([mx-w*0.14, my, mx-w*0.05, my+h*0.03, mx+w*0.05, my-h*0.01, mx+w*0.14, my+h*0.02], fill=(70,40,38), width=max(2, int(w*0.03)))
    else:
        d.line([mx-w*0.1, my, mx+w*0.1, my], fill=(70,40,38), width=max(2, int(w*0.03)))

def draw_arm(d, shoulder, hand, s, shirt, skin, sleeve_to=0.45):
    mid = (shoulder[0] + (hand[0]-shoulder[0])*sleeve_to, shoulder[1] + (hand[1]-shoulder[1])*sleeve_to)
    d.line([shoulder, mid], fill=shirt, width=int(21*s))
    d.line([mid, hand], fill=skin, width=int(16*s))
    d.ellipse([hand[0]-9*s, hand[1]-9*s, hand[0]+9*s, hand[1]+9*s], fill=skin)

def draw_character(d, cx, base_y, s, char, pose="idle", speaking=False, t=0.0, seed=0, mood="neutral"):
    if pose == "shiver" or pose == "hug_self":
        cx += math.sin(t*38 + seed) * 2.2 * s
    # legs + shoes
    leg_w = 26*s
    for dx in (-32*s, 14*s):
        d.rectangle([cx+dx, base_y-92*s, cx+dx+leg_w, base_y-16*s], fill=char["pants"])
        d.rectangle([cx+dx-4*s, base_y-16*s, cx+dx+leg_w+8*s, base_y], fill=(32,30,36))
    # torso (parka is puffier)
    tw = (76 if pose == "parka_mug" else 62) * s
    torso_top = base_y - 248*s
    rr(d, [cx-tw, torso_top, cx+tw, base_y-78*s], int(14*s), char["shirt"] if pose != "parka_mug" else shade(char["shirt"], 0.82))
    if pose == "parka_mug":
        for yy in (torso_top+34*s, torso_top+74*s, torso_top+114*s):
            d.line([cx-tw+4*s, yy, cx+tw-4*s, yy], fill=shade(char["shirt"], 0.62), width=max(2, int(5*s)))
    # badge
    d.rectangle([cx-tw*0.55, torso_top+52*s, cx-tw*0.1, torso_top+88*s], fill=WHITE)
    d.line([cx-tw*0.5, torso_top+62*s, cx-tw*0.15, torso_top+62*s], fill=(120,120,130), width=max(1, int(3*s)))
    sy = torso_top + 26*s  # shoulders
    shL, shR = (cx-tw, sy), (cx+tw, sy)
    hipL, hipR = (cx-tw*0.85, base_y-92*s), (cx+tw*0.85, base_y-92*s)
    wave = math.sin(t*7 + seed) * 10 * s if speaking else 0
    if pose == "arms_crossed":
        draw_arm(d, shL, (cx+tw*0.55, sy+58*s), s, char["shirt"], char["skin"])
        draw_arm(d, shR, (cx-tw*0.55, sy+78*s), s, char["shirt"], char["skin"])
    elif pose == "hug_self":
        draw_arm(d, shL, (cx+tw*0.8, sy+30*s), s, char["shirt"], char["skin"])
        draw_arm(d, shR, (cx-tw*0.8, sy+30*s), s, char["shirt"], char["skin"])
    elif pose == "point":
        draw_arm(d, shL, hipL, s, char["shirt"], char["skin"])
        draw_arm(d, shR, (cx+tw+78*s, sy+6*s), s, char["shirt"], char["skin"])
    elif pose == "parka_mug":
        draw_arm(d, shL, (cx-16*s, sy+92*s), s, char["shirt"], char["skin"])
        draw_arm(d, shR, (cx+18*s, sy+92*s), s, char["shirt"], char["skin"])
        d.rectangle([cx-17*s, sy+64*s, cx+19*s, sy+96*s], fill=(240,240,245), outline=(150,150,160))
        d.rectangle([cx-17*s, sy+64*s, cx+19*s, sy+76*s], fill=(120,74,40))
    elif pose == "fanning":
        draw_arm(d, shL, hipL, s, char["shirt"], char["skin"])
        hx, hy = cx+tw+52*s, sy-8*s + math.sin(t*10+seed)*16*s
        draw_arm(d, shR, (hx, hy), s, char["shirt"], char["skin"])
        ang = math.sin(t*10+seed)*0.5
        px2, py2 = hx+44*s*math.cos(ang), hy-44*s*math.sin(ang)-18*s
        d.polygon([(hx, hy), (hx+40*s, hy-30*s), (px2, py2), (hx+10*s, hy-26*s)], fill=WHITE, outline=(170,170,180))
    elif pose == "headphones":
        draw_arm(d, shL, hipL, s, char["shirt"], char["skin"])
        draw_arm(d, shR, (cx+tw*0.7, sy+52*s+wave), s, char["shirt"], char["skin"])
    else:  # idle / shiver default arms, gesturing when speaking
        draw_arm(d, shL, (hipL[0], hipL[1]+wave*0.4), s, char["shirt"], char["skin"])
        draw_arm(d, shR, ((hipR[0] if not speaking else cx+tw+16*s), (hipR[1] if not speaking else sy+58*s+wave)), s, char["shirt"], char["skin"])
    if pose == "shiver":
        cx += 0  # jitter already applied to body origin approximations via head below
    # head
    hw, hh = 112*s, 104*s
    hx, hy = cx-hw/2, torso_top-hh+14*s
    jitter = math.sin(t*38+seed)*2.2*s if pose in ("shiver", "hug_self") else 0
    draw_head(d, hx+jitter, hy, hw, hh, char, mood, speaking, t, seed)
    if pose == "headphones":
        d.arc([hx-8*s, hy-20*s, hx+hw+8*s, hy+hh*0.5], 180, 360, fill=(30,30,36), width=max(3, int(9*s)))
        d.rectangle([hx-10*s, hy+hh*0.34, hx+6*s, hy+hh*0.62], fill=(30,30,36))
        d.rectangle([hx+hw-6*s, hy+hh*0.34, hx+hw+10*s, hy+hh*0.62], fill=(30,30,36))

# ---------- scenes ----------
def draw_office(d, t, temp="16°C", labeled=False):
    # wall bands
    for i in range(20):
        f = i/19
        c = tuple(int((196+(214-196)*f)) for _ in range(1))  # placeholder replaced below
        col = (int(196+34*f), int(208+26*f), int(214+18*f))
        d.rectangle([0, int(640*f), W, int(640*(f+1/19))+1], fill=col)
    # floor
    d.rectangle([0, 640, W, H], fill=(150, 142, 128))
    for i in range(6):
        d.line([0, 680+i*48, W, 660+i*48], fill=(128, 120, 106), width=2)
    # window (left)
    d.rectangle([26, 76, 216, 316], fill=(168, 214, 240), outline=WHITE, width=8)
    d.ellipse([52, 96, 96, 140], fill=(255, 222, 110))
    for cx in (70, 130, 180):
        d.ellipse([cx-24, 252, cx+24, 300], fill=(96, 176, 92)); d.rectangle([cx-4, 292, cx+4, 314], fill=(110, 84, 56))
    d.line([26, 196, 216, 196], fill=WHITE, width=6)
    # whiteboard (right)
    d.rectangle([318, 66, 512, 286], fill=WHITE, outline=(150,158,168), width=5)
    d.text((334, 80), "PLAN?", fill=(40, 70, 130), font=font(24))
    for i, yy in enumerate(range(122, 258, 30)):
        wlen = 150 - i*16
        d.line([334, yy, 334+wlen, yy], fill=(170, 178, 190), width=5)
    d.line([340, 250, 400, 210, 470, 226], fill=(220, 70, 60), width=5)
    # clock (left top)
    ccx, ccy, cr = 262, 120, 34
    d.ellipse([ccx-cr, ccy-cr, ccx+cr, ccy+cr], fill=WHITE, outline=(90,96,106), width=4)
    ang = math.radians(300 + (t*2) % 360)
    d.line([ccx, ccy, ccx+cr*0.55*math.cos(ang), ccy+cr*0.55*math.sin(ang)], fill=(40,40,46), width=4)
    d.line([ccx, ccy, ccx-cr*0.4, ccy-cr*0.25], fill=(40,40,46), width=4)
    draw_thermostat(d, 434, 330, 76, 104, temp, labeled, small=True)
    # desk surface behind characters
    d.rectangle([0, 606, W, 640], fill=(196, 172, 140))
    d.rectangle([0, 640, W, 656], fill=(150, 128, 100))

def draw_thermostat(d, x, y, w, h, temp, labeled=False, small=False, t=0.0):
    rr(d, [x, y, x+w, y+h], 8, WHITE)
    d.rounded_rectangle([x+6, y+6, x+w-6, y+h*0.52], radius=6, fill=(16, 54, 66))
    d.text((x+w/2, y+h*0.29), temp, fill=(140, 240, 220), font=font(30 if not small else 20), anchor="mm")
    for i, bx in enumerate((0.3, 0.5, 0.7)):
        d.ellipse([x+w*bx-8, y+h*0.62, x+w*bx+8, y+h*0.62+16], fill=(170,180,192), outline=(110,120,132))
    if labeled:
        d.polygon([(x-6, y+h*0.72), (x+w+14, y+h*0.58), (x+w+14, y+h*0.92), (x-6, y+h*1.06)], fill=(255, 214, 64), outline=(120,100,20))
        d.text((x+w/2+4, y+h*0.82), "DO NOT TOUCH", fill=(30,24,10), font=font(15 if small else 26), anchor="mm")

def draw_labeled_tape(img, x, y, w, text, angle=-10):
    from PIL import Image, ImageDraw
    tw = int(w); th = int(w*0.22)
    tile = Image.new("RGBA", (tw+80, th+60), (0,0,0,0))
    td = ImageDraw.Draw(tile)
    td.rounded_rectangle([40, 20, 40+tw, 20+th], radius=8, fill=(255, 214, 64, 255), outline=(120,100,20,255))
    td.text((40+tw/2, 20+th/2), text, fill=(30,24,10), font=font(30), anchor="mm")
    tile = tile.rotate(angle, expand=True, resample=2)
    img.alpha_composite(tile, (int(x), int(y))) if img.mode == "RGBA" else img.paste(tile, (int(x), int(y)), tile)

# ---------- captions ----------
def wrap(draw, text, fnt, maxw):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= maxw or not cur: cur = trial
        else: lines.append(cur); cur = word
    if cur: lines.append(cur)
    return lines

def draw_caption(img, role, chip_color, text, keyword, speaking=True):
    d = ImageDraw.Draw(img)
    fnt, chipf = font(29), font(19)
    kw_words = set(re.sub(r"[^a-z0-9 ]", "", keyword.lower()).split()) if keyword else set()
    lines = wrap(d, text, fnt, 430)
    bh = len(lines)*38 + 26
    y0 = H - 26 - bh
    d.rounded_rectangle([18+3, y0+3, 18+462+3, y0+bh+3], radius=10, fill=(0,0,0))
    rr(d, [18, y0, 480, y0+bh], 10, NAVY)
    # role chip
    tw = d.textlength(role, font=chipf) + 18
    rr(d, [18, y0-26, 18+tw, y0+2], 6, chip_color)
    d.text((27, y0-13), role, fill=WHITE, font=chipf, anchor="lm")
    y = y0 + 13
    for line in lines:
        x = 32
        for word in line.split():
            clean = re.sub(r"[^a-z0-9]", "", word.lower())
            col = YELLOW if clean in kw_words else WHITE
            d.text((x, y), word, fill=col, font=fnt)
            x += d.textlength(word + " ", font=fnt)
        y += 38
    d.text((W-16, H-30), img.info.get("brand", ""), fill=WHITE, font=font(17), anchor="rs")

# ---------- scene composition ----------
def render_frame(spec, seg, t_local, t_abs, frame_idx):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H), (204, 214, 222))
    d = ImageDraw.Draw(img)
    chars = spec["characters"]
    for _c in chars.values():
        for _k in ("shirt", "skin", "hair", "pants"):
            _c[_k] = tuple(_c[_k])
    chars["Priya"]["glasses"] = True; chars["Nia"]["glasses"] = True
    shot = seg.get("shot", "wide"); poses = seg.get("pose", {})
    temp = seg.get("temp", "16°C"); labeled = seg.get("shot") == "insert" and seg.get("speaker") == "Priya" and "forever" in seg.get("text", "")
    speaker = seg.get("speaker")
    speaking = seg.get("speak", True)
    if shot == "insert":
        for i in range(16):
            f = i/15; d.rectangle([0, int(H*f), W, int(H*(f+1/16))+1], fill=(int(196+20*f), int(206+16*f), int(212+10*f)))
        big = 270
        draw_thermostat(d, (W-big)//2, 250, big, big*1.35, temp, labeled=False, small=False, t=t_abs)
        # pressing finger + hand from right (skip finger when tape is being applied)
        if not labeled:
            fy = 250 + big*1.35*0.62
            skin = chars[speaker]["skin"]
            d.rounded_rectangle([300, fy-13, 420, fy+13], radius=12, fill=skin, outline=shade(skin, 0.75))
            d.ellipse([400, fy-30, 480, fy+34], fill=skin, outline=shade(skin, 0.75))
            d.rectangle([468, fy-30, 540, fy+34], fill=skin)
        if labeled:
            rgba = img.convert("RGBA"); draw_labeled_tape(rgba, 70, 520, 330, "DO NOT TOUCH")
            img = rgba.convert("RGB"); d = ImageDraw.Draw(img)
    elif shot == "closeup":
        draw_office(d, t_abs, temp, labeled=False)
        order = list(chars.keys())
        main = speaker
        others = [c for c in order if c != main]
        # foreground other (right edge, softer scale)
        oc = others[0]
        draw_character(d, 492, 930, 1.55, chars[oc], poses.get(oc, "idle"), False, t_abs, seed=3)
        mood = "deadpan" if seg.get("keyword") in ("Coffee duty",) else "neutral"
        draw_character(d, 235, 905, 2.05, chars[main], poses.get(main, "idle"), speaking, t_abs, seed=1, mood=mood)
    else:  # wide
        draw_office(d, t_abs, temp, labeled=False)
        layout = [("Sam", 105, 0.92), ("Priya", 262, 0.98), ("Leo", 415, 0.94)]
        # Nia appears in wide only if posed
        if "Nia" in poses: layout = [("Sam", 82, 0.9), ("Priya", 218, 0.94), ("Nia", 338, 0.92), ("Leo", 452, 0.88)]
        for name, cx, s in layout:
            mood = "grimace" if poses.get(name) == "shiver" else "neutral"
            draw_character(d, cx, 782, s, chars[name], poses.get(name, "idle"), speaking and name == speaker, t_abs, seed=len(name), mood=mood)
    if seg.get("shot") == "title":
        d.rectangle([0, 0, W, H], fill=NAVY)
        title = seg.get("title", spec["title"])
        words = title.split()
        mid = (len(words)+1)//2
        l1, l2 = " ".join(words[:mid]), " ".join(words[mid:])
        d.rounded_rectangle([46, 350, W-46, 560], radius=12, fill=(14, 26, 44), outline=WHITE, width=3)
        def fit_px(txt):
            px = 54
            while px > 20 and d.textlength(txt, font=font(px)) > W-130: px -= 4
            return px
        d.text((W/2, 420), l1, fill=WHITE, font=font(fit_px(l1)), anchor="mm")
        if l2: d.text((W/2, 492), l2, fill=YELLOW, font=font(fit_px(l2)), anchor="mm")
        d.text((W/2, 640), spec.get("brand", ""), fill=WHITE, font=font(24), anchor="mm")
        return img
    img.info["brand"] = spec.get("brand", "")
    role = chars[speaker]["role"]; chip = tuple(shade(chars[speaker]["shirt"], 0.75))
    # caption drawn on RGB copy (brand text uses img.info after draw_caption recreates Draw)
    draw_caption(img, role, chip, seg["text"], seg.get("keyword", ""))
    return img

# ---------- audio ----------
def ffprobe_dur(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                           capture_output=True, text=True, timeout=60)
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception: return None

def tts_lines(spec, workdir, engine):
    """Return (list of audio paths or None per segment, engine_used)."""
    segs = spec["segments"]; paths = [None]*len(segs)
    if engine == "none": return paths, "none"
    audio_dir = Path(workdir) / "tts"; audio_dir.mkdir(parents=True, exist_ok=True)
    engines = [engine] if engine != "auto" else ["edge", "gtts", "espeak"]
    for eng in engines:
        ok = True; tmp_paths = []
        try:
            if eng == "edge":
                import edge_tts
                async def one(text, voice, out):
                    await edge_tts.Communicate(text, voice, rate="+35%").save(out)
                for i, seg in enumerate(segs):
                    out = audio_dir / f"line{i:02d}.mp3"
                    asyncio.run(one(seg["text"], spec["characters"][seg["speaker"]]["voice"], str(out)))
                    tmp_paths.append(out)
            elif eng == "gtts":
                from gtts import gTTS
                for i, seg in enumerate(segs):
                    out = audio_dir / f"line{i:02d}.mp3"; gTTS(seg["text"], lang="en").save(str(out)); tmp_paths.append(out)
            elif eng == "espeak":
                exe = shutil.which("espeak-ng") or shutil.which("espeak")
                if not exe: raise RuntimeError("no espeak")
                for i, seg in enumerate(segs):
                    out = audio_dir / f"line{i:02d}.wav"
                    subprocess.run([exe, "-s", "165", "-v", "en", "-w", str(out), seg["text"]], check=True, timeout=60)
                    tmp_paths.append(out)
            else: raise RuntimeError(f"unknown engine {eng}")
        except Exception as e:
            print(f"TTS engine {eng} failed: {e}", file=sys.stderr); ok = False; tmp_paths = []
        if ok and len(tmp_paths) == len(segs):
            return tmp_paths, eng
    return paths, "none"

def build_timeline(spec, audio_paths):
    segs = []; t = 1.4  # title card hold
    for i, seg in enumerate(spec["segments"]):
        dur = ffprobe_dur(audio_paths[i]) if audio_paths[i] else None
        if not dur: dur = max(1.6, len(seg["text"].split()) / 2.55)
        seg_dur = dur + 0.45
        segs.append({**seg, "start": round(t, 2), "dur": round(seg_dur, 2), "audio_dur": round(dur, 2)})
        t += seg_dur + 0.2
    return segs, t + 0.4

def build_audio(workdir, timeline, audio_paths, total):
    wd = Path(workdir); wd.mkdir(parents=True, exist_ok=True)
    # title silence + per-segment padded wavs
    parts = []
    def pad(src, dur, out):
        if src:
            subprocess.run(["ffmpeg", "-y", "-i", str(src), "-af", f"apad,atrim=0:{dur}",
                            "-ar", "44100", "-ac", "2", str(out)], check=True, capture_output=True, timeout=120)
        else:
            subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                            "-af", f"atrim=0:{dur}", str(out)], check=True, capture_output=True, timeout=120)
        return out
    parts.append(pad(None, 1.4, wd / "p_title.wav"))
    for i, seg in enumerate(timeline):
        parts.append(pad(audio_paths[i] if audio_paths else None, seg["dur"], wd / f"p{i:02d}.wav"))
        parts.append(pad(None, 0.2, wd / f"p{i:02d}_gap.wav"))
    lst = wd / "concat.txt"; lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    mix = wd / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", str(mix)],
                   check=True, capture_output=True, timeout=300)
    return mix

# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", default="work/episode")
    ap.add_argument("--tts", default="auto", choices=["auto", "edge", "gtts", "espeak", "none"])
    ap.add_argument("--preview-seconds", type=float, default=0, help="render only first N seconds (local test)")
    args = ap.parse_args()

    spec = json.loads(Path(args.spec).read_text())
    wd = Path(args.workdir); frames_dir = wd / "frames"; frames_dir.mkdir(parents=True, exist_ok=True)
    audio_paths, engine_used = tts_lines(spec, wd, args.tts)
    print(f"TTS engine: {engine_used}")
    timeline, total = build_timeline(spec, audio_paths)
    print(f"Timeline total {total:.1f}s:", [(s["speaker"], s["start"], s["dur"]) for s in timeline])

    title_seg = {"shot": "title", "speaker": timeline[0]["speaker"] if timeline else "Sam",
                 "text": "", "title": spec["title"], "start": 0.0, "dur": 1.4}
    render_total = min(total, args.preview_seconds) if args.preview_seconds else total
    n_frames = int(render_total * FPS)
    for f in range(n_frames):
        t = f / FPS
        if t < 1.4: seg = title_seg; tloc = t
        else:
            seg = next((s for s in timeline if s["start"] <= t < s["start"] + s["dur"]), timeline[-1])
            tloc = t - seg["start"]
            seg = {**seg, "speak": True}
        img = render_frame(spec, seg, tloc, t, f)
        img.save(frames_dir / f"f{f:04d}.jpg", quality=88)
        if f % 60 == 0: print(f"frame {f}/{n_frames} t={t:.1f}s shot={seg.get('shot')}")
    subprocess.run(["rm", "-f", str(frames_dir / "done.txt")])
    (frames_dir / "done.txt").write_text(str(n_frames))

    if args.preview_seconds:
        print(f"Preview rendered {n_frames} frames (no encode) -> {frames_dir}"); return 0

    mix = build_audio(wd, timeline, audio_paths, total)
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(frames_dir / "f%04d.jpg"),
                    "-i", str(mix), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)],
                   check=True, capture_output=True, timeout=900)
    # contact sheet
    sheet = out.parent / "contact-sheet.jpg"
    subprocess.run(["ffmpeg", "-y", "-i", str(out), "-vf", "fps=1/3,scale=270:-2,tile=4x3:padding=4:margin=4",
                    "-frames:v", "1", str(sheet)], capture_output=True, timeout=300)
    # report + captions
    desc = f"{spec['title'].title()}\n\n{spec.get('description_hook','')}\n\n{spec.get('tag_prompt','')}\n\n{' '.join(spec.get('hashtags', []))}\n"
    (out.parent / "captions.txt").write_text(desc)
    lines = [f"# {spec['title']} — render report", "",
             f"- Duration: {total:.1f}s · {W}x{H} @ {FPS}fps · TTS engine: {engine_used}",
             f"- Output: {out} ({out.stat().st_size/1024:.0f} KB) · contact sheet: {sheet}", "",
             "## Timeline"]
    for s in timeline:
        lines.append(f"- [{s['start']:5.1f}s +{s['dur']:.1f}s] ({s['shot']}) {s['speaker']}: {s['text']}")
    lines += ["", "## Post caption", "", desc]
    (out.parent / "EPISODE.md").write_text("\n".join(lines))
    print(f"DONE {out} {total:.1f}s contact={sheet}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
