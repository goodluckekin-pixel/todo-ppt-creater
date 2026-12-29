#!/usr/bin/env python3
"""Build a self-contained HTML timeline preview from a PPT Master project.

Uses only the Python standard library and browser-native SVG/audio/caption APIs.
No FFmpeg, ffprobe, Node, Chromium, or PowerPoint is required.

Inputs (project directory):
  svg_output/*.svg                 page visuals, in export order
  audio/<stem>.mp3                 page-local narration
  audio/<stem>.srt                 page-local captions
  narration_animations.json        SRT-anchored animation timing (preferred)
  animations.json                  canonical animation timing (fallback)
"""

import argparse
import base64
import json
import os
import re
from pathlib import Path

AUDIO_LEAD = 0.4  # matches the PPTX narration start delay

TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · HTML 视频预览</title>
<style>
  :root { color-scheme: dark; --bg:#0b1020; --panel:#141b30; --line:#2a3554; --text:#eef2ff; --muted:#9aa8c7; --accent:#5b9dff; }
  * { box-sizing:border-box; }
  body { margin:0; min-height:100vh; background:radial-gradient(1200px 600px at 50% -10%,#1b2a52 0%,var(--bg) 70%);
         color:var(--text); font:14px/1.5 "Microsoft YaHei",-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
         display:flex; align-items:center; justify-content:center; padding:20px; }
  .player { width:min(1120px,100%); background:var(--panel); border:1px solid var(--line); border-radius:16px;
            box-shadow:0 24px 70px rgba(0,0,0,.45); overflow:hidden; }
  .bar { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 18px; border-bottom:1px solid var(--line); }
  .bar h1 { margin:0; font-size:15px; font-weight:600; letter-spacing:.02em; }
  .badge { font-size:12px; color:var(--muted); border:1px solid var(--line); padding:3px 9px; border-radius:999px; }
  .stage-wrap { position:relative; width:100%; aspect-ratio:16/9; background:#050814; overflow:hidden; }
  .stage { position:absolute; inset:0; }
  .stage svg { width:100%; height:100%; display:block; }
  .stage svg > g { will-change:opacity,transform,clip-path; }
  .caption { position:absolute; left:50%; bottom:5.5%; transform:translateX(-50%);
             max-width:84%; padding:8px 18px; border-radius:10px; background:rgba(4,8,20,.78);
             color:#fff; font-size:clamp(14px,2vw,22px); text-align:center; line-height:1.45;
             text-shadow:0 1px 2px rgba(0,0,0,.6); pointer-events:none; opacity:0; transition:opacity .12s; }
  .caption.on { opacity:1; }
  .controls { padding:14px 18px 16px; display:flex; flex-direction:column; gap:12px; }
  .seek { width:100%; accent-color:var(--accent); cursor:pointer; }
  .row { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
  button { background:#1d2847; color:var(--text); border:1px solid var(--line); border-radius:9px;
           padding:7px 13px; cursor:pointer; font:inherit; }
  button:hover { background:#27375f; border-color:#3d5490; }
  button.primary { background:var(--accent); border-color:var(--accent); color:#06122b; font-weight:700; min-width:78px; }
  .time { margin-left:auto; font-variant-numeric:tabular-nums; color:var(--muted); font-size:13px; }
  select { background:#1d2847; color:var(--text); border:1px solid var(--line); border-radius:9px; padding:6px 8px; }
  .pages { display:flex; gap:6px; flex-wrap:wrap; }
  .pages button { padding:4px 10px; font-size:12px; }
  .pages button.active { background:var(--accent); color:#06122b; border-color:var(--accent); font-weight:700; }
  .hint { padding:0 18px 14px; color:var(--muted); font-size:12px; }
</style>
</head>
<body>
<div class="player">
  <div class="bar"><h1>__TITLE__</h1><span class="badge">纯 HTML 预览 · 无 FFmpeg / 无外部依赖</span></div>
  <div class="stage-wrap">
    <div class="stage" id="stage"></div>
    <div class="caption" id="caption"></div>
  </div>
  <div class="controls">
    <input class="seek" id="seek" type="range" min="0" max="1000" value="0" aria-label="播放进度">
    <div class="row">
      <button class="primary" id="play">播放</button>
      <button id="prev">上一页</button>
      <button id="next">下一页</button>
      <button id="replay">重播</button>
      <div class="pages" id="pages"></div>
      <select id="rate" aria-label="倍速"><option value="0.75">0.75x</option><option value="1" selected>1.0x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option></select>
      <button id="cc">字幕：开</button>
      <span class="time" id="time">0:00 / 0:00</span>
    </div>
  </div>
  <div class="hint">动画与字幕按页级旁白时间轴驱动；拖动进度条可任意回看。此预览为 HTML 时间轴，不是 MP4 文件。</div>
</div>
<audio id="audio" preload="auto"></audio>
<script>
const PAGES = __PAGES_JSON__;
const LEAD = __LEAD__;
const audio = document.getElementById('audio');
const stage = document.getElementById('stage');
const caption = document.getElementById('caption');
const seek = document.getElementById('seek');
const playBtn = document.getElementById('play');
const timeEl = document.getElementById('time');
const pagesEl = document.getElementById('pages');
const ccBtn = document.getElementById('cc');
const rateEl = document.getElementById('rate');
let index = 0, showingCC = true, raf = 0, groups = [];

function fmt(s) { s = Math.max(0, s|0); return Math.floor(s/60) + ':' + String(s%60).padStart(2,'0'); }
function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }

function loadPage(i, autoplay) {
  index = clamp(i, 0, PAGES.length - 1);
  const p = PAGES[index];
  stage.innerHTML = p.svg;
  audio.src = p.audio;
  audio.playbackRate = Number(rateEl.value);
  groups = p.anims.map(a => ({ node: stage.querySelector('g[id="' + a.id + '"]'), ...a }))
                  .filter(a => a.node);
  [...pagesEl.children].forEach((b, k) => b.classList.toggle('active', k === index));
  render();
  if (autoplay) audio.play().catch(() => {});
}

function applyEffect(node, effect, k) {
  k = clamp(k, 0, 1);
  const ease = 1 - Math.pow(1 - k, 3);
  node.style.opacity = String(ease);
  let transform = '', clip = 'none';
  if (effect === 'entrance_rise_up') transform = 'translateY(' + ((1-ease)*28).toFixed(2) + 'px)';
  else if (effect === 'entrance_descend') transform = 'translateY(' + (-(1-ease)*28).toFixed(2) + 'px)';
  else if (effect === 'entrance_zoom') transform = 'scale(' + (0.88 + 0.12*ease).toFixed(4) + ')';
  else if (effect === 'entrance_wipe') clip = 'inset(0 ' + ((1-ease)*100).toFixed(2) + '% 0 0)';
  node.style.transform = transform;
  node.style.clipPath = clip;
}

function render() {
  const p = PAGES[index];
  const t = (audio.currentTime || 0) + LEAD;
  for (const g of groups) {
    const k = (t - g.start) / g.duration;
    applyEffect(g.node, g.effect, k);
  }
  const cue = p.cues.find(c => t >= c.start && t < c.end);
  caption.textContent = cue ? cue.text : '';
  caption.classList.toggle('on', Boolean(showingCC && cue));
  const total = PAGES.reduce((s, x) => s + x.duration, 0);
  const elapsed = PAGES.slice(0, index).reduce((s, x) => s + x.duration, 0) + (audio.currentTime || 0);
  seek.value = String(Math.round(clamp(elapsed / total, 0, 1) * 1000));
  timeEl.textContent = fmt(elapsed) + ' / ' + fmt(total);
  playBtn.textContent = audio.paused ? '播放' : '暂停';
}

function tick() {
  render();
  raf = requestAnimationFrame(tick);
}

playBtn.onclick = () => { if (audio.paused) audio.play().catch(() => {}); else audio.pause(); };
document.getElementById('prev').onclick = () => loadPage(index - 1, !audio.paused);
document.getElementById('next').onclick = () => loadPage(index + 1, !audio.paused);
document.getElementById('replay').onclick = () => { audio.currentTime = 0; loadPage(0, true); };
ccBtn.onclick = () => { showingCC = !showingCC; ccBtn.textContent = '字幕：' + (showingCC ? '开' : '关'); render(); };
rateEl.onchange = () => { audio.playbackRate = Number(rateEl.value); };
seek.oninput = () => {
  const total = PAGES.reduce((s, x) => s + x.duration, 0);
  let target = Number(seek.value) / 1000 * total;
  for (let i = 0; i < PAGES.length; i++) {
    if (target < PAGES[i].duration || i === PAGES.length - 1) {
      const wasPlaying = !audio.paused;
      loadPage(i, false);
      audio.currentTime = clamp(target, 0, PAGES[i].duration - 0.01);
      if (wasPlaying) audio.play().catch(() => {});
      render();
      return;
    }
    target -= PAGES[i].duration;
  }
};
audio.addEventListener('ended', () => { if (index < PAGES.length - 1) loadPage(index + 1, true); else playBtn.textContent = '播放'; });
audio.addEventListener('play', render);
audio.addEventListener('pause', render);

PAGES.forEach((p, i) => {
  const b = document.createElement('button');
  b.textContent = String(i + 1).padStart(2, '0');
  b.title = p.name;
  b.onclick = () => loadPage(i, !audio.paused);
  pagesEl.appendChild(b);
});
loadPage(0, false);
tick();
</script>
</body>
</html>
"""


def parse_srt(text):
    cues = []
    for block in re.split(r"\r?\n\s*\r?\n", text.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 2:
            continue
        match = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[1])
        if not match:
            continue
        nums = [int(x) for x in match.groups()]
        start = nums[0] * 3600 + nums[1] * 60 + nums[2] + nums[3] / 1000
        end = nums[4] * 3600 + nums[5] * 60 + nums[6] + nums[7] / 1000
        cues.append({"start": start, "end": end, "text": "\n".join(lines[2:])})
    return cues


MP3_BITRATES_L3 = {
    3: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
MP3_BITRATES_L3[0] = MP3_BITRATES_L3[2]
MP3_SAMPLE_RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def mp3_duration(data):
    """Estimate CBR MP3 duration from its first frame header (no FFmpeg needed)."""
    pos = 0
    if data[:3] == b"ID3" and len(data) >= 10:
        size = 0
        for byte in data[6:10]:
            size = (size << 7) | (byte & 0x7F)
        pos = 10 + size
    while pos + 4 < len(data):
        if data[pos] == 0xFF and (data[pos + 1] & 0xE0) == 0xE0:
            b1, b2 = data[pos + 1], data[pos + 2]
            version = (b1 >> 3) & 0x03
            layer = (b1 >> 1) & 0x03
            bitrate_idx = (b2 >> 4) & 0x0F
            rate_idx = (b2 >> 2) & 0x03
            if version in MP3_BITRATES_L3 and layer == 1 and 0 < bitrate_idx < 15 and rate_idx < 3:
                bitrate = MP3_BITRATES_L3[version][bitrate_idx] * 1000
                rate = MP3_SAMPLE_RATES[version][rate_idx]
                return (len(data) - pos) * 8 / bitrate, rate
            pos += 1
        else:
            pos += 1
    return None


def absolute_anims(config, stem):
    slide = (config.get("slides") or {}).get(stem) or {}
    groups = slide.get("groups") or {}
    items = sorted(groups.items(), key=lambda kv: (kv[1].get("order", 0), kv[0]))
    result, cursor = [], 0.0
    for name, spec in items:
        cursor += float(spec.get("delay", 0))
        duration = max(0.05, float(spec.get("duration", 0.4)))
        result.append({"id": name, "effect": spec.get("effect", "entrance_fade"),
                       "start": round(cursor, 4), "duration": round(duration, 4)})
        cursor += duration
    return result


def build(project, output, embed_audio=True):
    project = Path(project).resolve()
    svgs = sorted((project / "svg_output").glob("*.svg"))
    if not svgs:
        raise ValueError("No svg_output/*.svg found in " + str(project))
    config_path = project / "narration_animations.json"
    if not config_path.is_file():
        config_path = project / "animations.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}

    pages = []
    for svg in svgs:
        stem = svg.stem
        mp3 = project / "audio" / f"{stem}.mp3"
        srt = project / "audio" / f"{stem}.srt"
        if not mp3.is_file():
            raise ValueError("Missing narration audio: " + str(mp3))
        raw = mp3.read_bytes()
        if embed_audio:
            audio_uri = "data:audio/mpeg;base64," + base64.b64encode(raw).decode("ascii")
        else:
            audio_uri = "../audio/" + mp3.name
        cues = parse_srt(srt.read_text(encoding="utf-8")) if srt.is_file() else []
        measured = mp3_duration(raw)
        if measured:
            duration = measured[0]
        elif cues:
            duration = max(c["end"] for c in cues) + 0.5
        else:
            duration = 15.0
        pages.append({
            "name": stem,
            "svg": svg.read_text(encoding="utf-8"),
            "audio": audio_uri,
            "duration": round(float(duration), 3),
            "cues": cues,
            "anims": absolute_anims(config, stem),
        })

    title = project.name
    html = (TEMPLATE.replace("__TITLE__", title)
                    .replace("__LEAD__", str(AUDIO_LEAD))
                    .replace("__PAGES_JSON__", json.dumps(pages, ensure_ascii=False)))
    output = Path(output).resolve() if output else project / "exports" / f"{project.name}_html_preview.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    print(f"HTML preview: {output} ({output.stat().st_size:,} bytes, {len(pages)} slides)")
    return output


def attach_link(pptx_path, html_path, output_pptx, slide_spec="1", label="▶ 播放动画解说"):
    """Add a clickable link button to a PPTX that opens the HTML preview."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.util import Inches, Pt

    prs = Presentation(str(pptx_path))
    if slide_spec == "all":
        targets = list(prs.slides)
    else:
        number = int(slide_spec)
        if not 1 <= number <= len(prs.slides):
            raise ValueError(f"Slide {number} is out of range (1..{len(prs.slides)}).")
        targets = [prs.slides[number - 1]]
    rel_target = Path(os.path.relpath(html_path, output_pptx.parent)).as_posix()
    for slide in targets:
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                       Inches(10.35), Inches(6.55), Inches(2.45), Inches(0.52))
        shape.name = "todo-html-preview-link"
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(0x2B, 0x6F, 0xF0)
        shape.line.fill.background()
        frame = shape.text_frame
        frame.clear()
        frame.word_wrap = False
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.margin_left = frame.margin_right = Inches(0.08)
        frame.margin_top = frame.margin_bottom = 0
        run = frame.paragraphs[0].add_run()
        run.text = label
        run.font.size = Pt(14)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        shape.click_action.hyperlink.address = rel_target
    output_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx))
    print(f"Linked PPTX: {output_pptx} ({len(targets)} slide(s) -> {rel_target})")
    return output_pptx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="PPT Master project directory")
    parser.add_argument("-o", "--output", type=Path, help="Output HTML file")
    parser.add_argument("--no-embed-audio", action="store_true",
                        help="Reference ../audio/*.mp3 instead of embedding audio as data URIs")
    parser.add_argument("--link-pptx", type=Path, help="Add a clickable HTML-preview link button to this PPTX")
    parser.add_argument("--pptx-out", type=Path, help="Output PPTX path (default: beside the HTML)")
    parser.add_argument("--slide", default="1", help="Slide number for the link button, or 'all' (default: 1)")
    parser.add_argument("--label", default="▶ 播放动画解说", help="Link button label")
    args = parser.parse_args()
    html = build(args.project, args.output, embed_audio=not args.no_embed_audio)
    if args.link_pptx:
        output_pptx = args.pptx_out or html.with_name(html.stem.replace("_html_preview", "") + "_link.pptx")
        attach_link(args.link_pptx, html, output_pptx, args.slide, args.label)


if __name__ == "__main__":
    main()
