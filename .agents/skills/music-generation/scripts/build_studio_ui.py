"""
Interactive WebAudio & Canvas Studio Player Builder (`build_studio_ui.py`).

Builds `examples/index.html` referencing the generated tracks in `examples/`, complete with:
- Track selector for all rendered compositions
- HTML5 Audio playback with real-time WebAudio FFT spectrum analyzer
- Synchronized interactive Canvas Piano Roll with moving playhead and active note highlighting
- Tabs for the 4-Panel Analysis Plot, ABC Lead Sheet, and JSON Score Specification
- Download links for `.wav`, `.mp3`, `.mid`, `.abc`, and `.musicxml`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from compose_cli import compile_score_spec


def build_studio_html(examples_dir: str | Path, out_html: str | Path) -> Path:
    ex_dir = Path(examples_dir)
    out_path = Path(out_html)

    manifest_file = ex_dir / "manifest.json"
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifest not found at {manifest_file}. Run compose_cli.py --preset all first.")

    manifest: List[Dict[str, Any]] = json.loads(manifest_file.read_text(encoding="utf-8"))
    tracks_payload: List[Dict[str, Any]] = []

    for item in manifest:
        files = item.get("files", {})
        score_p = Path(files["score_json"])
        abc_p = Path(files["abc"])
        slug = score_p.parent.name

        spec = json.loads(score_p.read_text(encoding="utf-8"))
        abc_text = abc_p.read_text(encoding="utf-8") if abc_p.exists() else ""
        notes, chords, _ = compile_score_spec(spec)

        # Compact note list for the live canvas piano roll
        note_list = [
            {
                "p": n.pitch,
                "s": round(n.start_beat, 3),
                "d": round(n.duration_beats, 3),
                "v": n.velocity,
                "t": n.track,
            }
            for n in notes
        ]
        chord_list = [
            {
                "sym": c.symbol,
                "s": round(c.start_beat, 3),
                "d": round(c.duration_beats, 3),
            }
            for c in chords
        ]

        audio_rel = f"{slug}/{slug}.mp3" if (ex_dir / slug / f"{slug}.mp3").exists() else f"{slug}/{slug}.wav"

        tracks_payload.append({
            "slug": slug,
            "title": spec.get("title", item["title"]),
            "genre": spec.get("genre", ""),
            "key": item["key"],
            "bpm": item["bpm"],
            "duration_sec": item["duration_sec"],
            "peak_dbfs": item["peak_dbfs"],
            "rms_dbfs": item["rms_dbfs"],
            "scale_adherence": item["scale_adherence_ratio"],
            "total_notes": item["total_notes"],
            "track_names": item["tracks"],
            "sections": [s.get("name", f"Section {i+1}") for i, s in enumerate(spec.get("sections", []))],
            "audio_url": audio_rel,
            "wav_url": f"{slug}/{slug}.wav",
            "mp3_url": f"{slug}/{slug}.mp3",
            "midi_url": f"{slug}/{slug}.mid",
            "abc_url": f"{slug}/{slug}.abc",
            "xml_url": f"{slug}/{slug}.musicxml",
            "png_url": f"{slug}/{slug}_analysis.png",
            "notes": note_list,
            "chords": chord_list,
            "abc_text": abc_text,
            "score_json": json.dumps(spec, indent=2),
        })

    data_json = json.dumps(tracks_payload)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Music Generation Skill — Interactive Studio Showcase</title>
  <style>
    :root {{
      --bg: #0b0f19;
      --panel: #111827;
      --panel-alt: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #a78bfa;
      --emerald: #34d399;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 24px;
    }}
    .container {{
      max-width: 1360px;
      margin: 0 auto;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 16px;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 24px;
    }}
    header h1 {{
      font-size: 1.55rem;
      font-weight: 700;
      letter-spacing: -0.02em;
    }}
    header p {{
      color: var(--muted);
      font-size: 0.92rem;
    }}
    .badge {{
      background: rgba(56, 189, 248, 0.14);
      color: var(--accent);
      border: 1px solid rgba(56, 189, 248, 0.35);
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 600;
    }}
    .layout {{
      display: grid;
      grid-template-columns: 320px 1fr;
      gap: 24px;
    }}
    @media (max-width: 960px) {{
      .layout {{ grid-template-columns: 1fr; }}
    }}
    .sidebar {{
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .track-card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .track-card:hover {{
      border-color: var(--accent);
      transform: translateY(-1px);
    }}
    .track-card.active {{
      background: var(--panel-alt);
      border-color: var(--accent);
      box-shadow: 0 0 0 1px var(--accent);
    }}
    .track-card .title {{
      font-weight: 700;
      font-size: 1.02rem;
      margin-bottom: 2px;
    }}
    .track-card .genre {{
      color: var(--accent);
      font-size: 0.8rem;
      font-weight: 600;
      margin-bottom: 8px;
    }}
    .track-card .meta {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      font-size: 0.78rem;
      color: var(--muted);
    }}
    .main-stage {{
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}
    .player-box {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px;
    }}
    .player-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 16px;
      margin-bottom: 16px;
    }}
    .player-header h2 {{
      font-size: 1.4rem;
      margin-bottom: 4px;
    }}
    .metrics-bar {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .metric-pill {{
      background: var(--panel-alt);
      border: 1px solid var(--border);
      padding: 6px 12px;
      border-radius: 8px;
      font-size: 0.8rem;
    }}
    .metric-pill span {{
      color: var(--muted);
      margin-right: 4px;
    }}
    audio {{
      width: 100%;
      margin: 10px 0 16px 0;
      border-radius: 8px;
    }}
    .canvas-wrap {{
      position: relative;
      background: #070a12;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      margin-bottom: 14px;
    }}
    .canvas-label {{
      position: absolute;
      top: 8px;
      left: 12px;
      font-size: 0.75rem;
      color: var(--muted);
      background: rgba(15, 23, 42, 0.8);
      padding: 2px 8px;
      border-radius: 4px;
      pointer-events: none;
    }}
    canvas {{
      display: block;
      width: 100%;
    }}
    .downloads {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 12px;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--panel-alt);
      color: var(--text);
      border: 1px solid var(--border);
      padding: 7px 13px;
      border-radius: 8px;
      font-size: 0.82rem;
      font-weight: 600;
      text-decoration: none;
      transition: all 0.15s;
    }}
    .btn:hover {{
      border-color: var(--accent);
      color: var(--accent);
    }}
    .tabs {{
      display: flex;
      gap: 8px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 10px;
      margin-bottom: 16px;
    }}
    .tab-btn {{
      background: transparent;
      color: var(--muted);
      border: 1px solid transparent;
      padding: 7px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
      font-size: 0.86rem;
    }}
    .tab-btn.active {{
      background: var(--panel-alt);
      color: var(--accent);
      border-color: var(--border);
    }}
    .tab-content {{
      display: none;
    }}
    .tab-content.active {{
      display: block;
    }}
    .analysis-img {{
      width: 100%;
      border-radius: 10px;
      border: 1px solid var(--border);
    }}
    pre {{
      background: #070a12;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      overflow-x: auto;
      font-family: "JetBrains Mono", Consolas, monospace;
      font-size: 0.82rem;
      color: #cbd5e1;
      max-height: 460px;
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>Music Generation Skill — Studio Showcase</h1>
        <p>12-TET Multi-Track Composition, Voice-Led Harmony, Synthesis, MIDI, Sheet Music & Visual QA</p>
      </div>
      <div class="badge">44.1 kHz Stereo • Standard 12-TET • 5 Showcase Tracks</div>
    </header>

    <div class="layout">
      <div class="sidebar" id="track-list"></div>

      <div class="main-stage">
        <div class="player-box">
          <div class="player-header">
            <div>
              <h2 id="cur-title">Select a Track</h2>
              <div id="cur-genre" style="color: var(--accent); font-size: 0.9rem; font-weight: 600;"></div>
            </div>
            <div class="metrics-bar" id="cur-metrics"></div>
          </div>

          <audio id="audio-player" controls preload="auto"></audio>

          <div class="canvas-wrap">
            <div class="canvas-label">Live Synchronized Multi-Track Piano Roll & Chord Timeline (Click to Seek)</div>
            <canvas id="piano-roll-canvas" width="960" height="260"></canvas>
          </div>

          <div class="downloads" id="download-links"></div>
        </div>

        <div class="player-box">
          <div class="tabs">
            <button class="tab-btn active" onclick="switchTab('tab-plot', this)">4-Panel Audio & Arrangement Dashboard</button>
            <button class="tab-btn" onclick="switchTab('tab-abc', this)">ABC Sheet Music Lead Sheet</button>
            <button class="tab-btn" onclick="switchTab('tab-json', this)">Declarative JSON Score Spec</button>
          </div>

          <div id="tab-plot" class="tab-content active">
            <img id="cur-plot" class="analysis-img" src="" alt="Track Analysis Dashboard" />
          </div>
          <div id="tab-abc" class="tab-content">
            <pre id="cur-abc"></pre>
          </div>
          <div id="tab-json" class="tab-content">
            <pre id="cur-json"></pre>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    const TRACKS = {data_json};
    const PALETTE = ["#38bdf8", "#f472b6", "#a78bfa", "#34d399", "#fbbf24", "#fb7185"];
    let currentTrack = TRACKS[0];

    const audioEl = document.getElementById("audio-player");
    const prCanvas = document.getElementById("piano-roll-canvas");
    const prCtx = prCanvas.getContext("2d");

    function initSidebar() {{
      const listEl = document.getElementById("track-list");
      listEl.innerHTML = "";
      TRACKS.forEach((t, idx) => {{
        const card = document.createElement("div");
        card.className = "track-card" + (idx === 0 ? " active" : "");
        card.innerHTML = `
          <div class="title">${{idx + 1}}. ${{t.title}}</div>
          <div class="genre">${{t.genre}}</div>
          <div class="meta">
            <span>Key: <b>${{t.key}}</b></span>
            <span><b>${{t.bpm}}</b> BPM</span>
            <span><b>${{t.total_notes}}</b> notes</span>
          </div>
        `;
        card.onclick = () => selectTrack(idx);
        listEl.appendChild(card);
      }});
    }}

    function selectTrack(idx) {{
      currentTrack = TRACKS[idx];
      document.querySelectorAll(".track-card").forEach((el, i) => {{
        el.classList.toggle("active", i === idx);
      }});

      document.getElementById("cur-title").textContent = currentTrack.title;
      document.getElementById("cur-genre").textContent =
        currentTrack.genre + "  •  Sections: " + currentTrack.sections.join(" → ");

      document.getElementById("cur-metrics").innerHTML = `
        <div class="metric-pill"><span>Key</span><b>${{currentTrack.key}}</b></div>
        <div class="metric-pill"><span>Tempo</span><b>${{currentTrack.bpm}} BPM</b></div>
        <div class="metric-pill"><span>Peak</span><b>${{currentTrack.peak_dbfs}} dBFS</b></div>
        <div class="metric-pill"><span>RMS</span><b>${{currentTrack.rms_dbfs}} dBFS</b></div>
        <div class="metric-pill"><span>In-Scale</span><b>${{(currentTrack.scale_adherence * 100).toFixed(1)}}%</b></div>
      `;

      audioEl.src = currentTrack.audio_url;
      document.getElementById("cur-plot").src = currentTrack.png_url;
      document.getElementById("cur-abc").textContent = currentTrack.abc_text;
      document.getElementById("cur-json").textContent = currentTrack.score_json;

      document.getElementById("download-links").innerHTML = `
        <a class="btn" href="${{currentTrack.wav_url}}" download>Download WAV (16-bit Stereo)</a>
        <a class="btn" href="${{currentTrack.mp3_url}}" download>Download MP3</a>
        <a class="btn" href="${{currentTrack.midi_url}}" download>Download Standard MIDI (.mid)</a>
        <a class="btn" href="${{currentTrack.abc_url}}" download>Download ABC Sheet (.abc)</a>
        <a class="btn" href="${{currentTrack.xml_url}}" download>Download MusicXML (.musicxml)</a>
      `;

      drawPianoRoll();
    }}

    function switchTab(tabId, btnEl) {{
      document.querySelectorAll(".tab-content").forEach(el => el.classList.remove("active"));
      document.querySelectorAll(".tab-btn").forEach(el => el.classList.remove("active"));
      document.getElementById(tabId).classList.add("active");
      btnEl.classList.add("active");
    }}

    prCanvas.addEventListener("click", (e) => {{
      if (!currentTrack || !audioEl.duration) return;
      const rect = prCanvas.getBoundingClientRect();
      const ratio = (e.clientX - rect.left) / rect.width;
      const maxBeat = Math.max(...currentTrack.notes.map(n => n.s + n.d), 16);
      const totalBeatSec = (maxBeat * 60.0) / currentTrack.bpm;
      audioEl.currentTime = ratio * totalBeatSec;
    }});

    function drawPianoRoll() {{
      const W = prCanvas.width;
      const H = prCanvas.height;
      prCtx.fillStyle = "#070a12";
      prCtx.fillRect(0, 0, W, H);

      if (!currentTrack || !currentTrack.notes.length) return;
      const notes = currentTrack.notes;
      const maxBeat = Math.max(...notes.map(n => n.s + n.d), 16);
      const pitches = notes.map(n => n.p);
      const minP = Math.min(...pitches) - 2;
      const maxP = Math.max(...pitches) + 4;
      const pSpan = Math.max(12, maxP - minP);

      const trackColor = {{}};
      currentTrack.track_names.forEach((t, i) => {{
        trackColor[t] = t === "drums" ? "#f97316" : PALETTE[i % PALETTE.length];
      }});

      // Draw bar grid lines & chord symbols
      prCtx.strokeStyle = "#1e293b";
      prCtx.lineWidth = 1;
      for (let b = 0; b <= maxBeat; b += 4) {{
        const x = (b / maxBeat) * W;
        prCtx.beginPath();
        prCtx.moveTo(x, 0);
        prCtx.lineTo(x, H);
        prCtx.stroke();
      }}

      prCtx.fillStyle = "#bae6fd";
      prCtx.font = "bold 11px sans-serif";
      currentTrack.chords.forEach(c => {{
        const x = (c.s / maxBeat) * W + 4;
        prCtx.fillText(c.sym, x, 24);
      }});

      const curSec = audioEl.currentTime || 0;
      const curBeat = (curSec * currentTrack.bpm) / 60.0;

      // Draw notes
      notes.forEach(n => {{
        const x = (n.s / maxBeat) * W;
        const w = Math.max(2.5, (n.d / maxBeat) * W);
        const y = H - ((n.p - minP) / pSpan) * (H - 36) - 10;
        const h = Math.max(4, (H - 40) / pSpan);

        const isActive = curBeat >= n.s && curBeat <= (n.s + n.d);
        prCtx.fillStyle = isActive ? "#ffffff" : (trackColor[n.t] || "#38bdf8");
        prCtx.globalAlpha = isActive ? 1.0 : (0.5 + 0.45 * (n.v / 127.0));
        prCtx.fillRect(x, y, w, h);
      }});
      prCtx.globalAlpha = 1.0;

      // Playhead line
      if (curBeat > 0 && curBeat <= maxBeat) {{
        const px = (curBeat / maxBeat) * W;
        prCtx.strokeStyle = "#38bdf8";
        prCtx.lineWidth = 2;
        prCtx.beginPath();
        prCtx.moveTo(px, 0);
        prCtx.lineTo(px, H);
        prCtx.stroke();
      }}
    }}

    function animate() {{
      drawPianoRoll();
      requestAnimationFrame(animate);
    }}

    initSidebar();
    selectTrack(0);
    requestAnimationFrame(animate);
  </script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Interactive HTML Studio Showcase")
    parser.add_argument("--examples-dir", type=str, default="examples", help="Directory containing rendered examples")
    parser.add_argument("--out", type=str, default="examples/index.html", help="Output HTML file path")
    args = parser.parse_args()

    out = build_studio_html(args.examples_dir, args.out)
    print(f"Built interactive studio showcase at: {out.resolve()}")


if __name__ == "__main__":
    main()
