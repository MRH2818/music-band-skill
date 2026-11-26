"""
Portfolio Example Generator & Interactive WebAudio Studio Builder.

Generates 5 complete multi-section compositions across distinct genres
(Synthwave, Lo-Fi Jazz, Cinematic Orchestral, Melodic House, Neo-Classical)
and builds a self-contained interactive HTML5/WebAudio DAW showcase (`examples/index.html`)
with live synchronized Piano Roll canvas, real-time FFT spectrum analyzer,
chord progression timeline, and sheet music viewer.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from compose_cli import build_track_bundle, compile_score_spec, get_builtin_specs
from band_agents import run_band_rehearsal

WORKSPACE_ROOT = SCRIPT_DIR.parent.parent.parent.parent
EXAMPLES_DIR = WORKSPACE_ROOT / "examples"


def get_portfolio_scores() -> List[Dict[str, Any]]:
    """Return 5 multi-section, melodically composed 12-TET score specifications from compose_cli."""
    builtins = get_builtin_specs()
    out = []
    descriptions = {
        "01_neon_horizon_synthwave": "Driving 116 BPM retrowave anthem in D Minor featuring 4-voice unison analog pads, 16th-note pulse bass, gated drums, and a soaring dual-section lead synth melody.",
        "02_rain_on_4th_lofi_jazz": "Laid-back 84 BPM jazz-hop beat in F Major with swung Rhodes electric piano 9th chords, walking upright bass, nylon acoustic guitar licks, and vibraphone counter-melodies.",
        "03_starlight_overture_cinematic": "Emotional film score in C Lydian / Major combining grand piano motifs, lush string ensemble harmonies, harp arpeggios, chimes, and deep cinematic bass.",
        "04_emerald_citadel_chiptune_vgm": "Upbeat 132 BPM adventure VGM / synth-pop anthem in E Minor featuring dual lead & counter-melody synths, Alberti bell arpeggios, and driving 16th bass.",
        "05_baroque_chaconne_g_minor": "Baroque-inspired chamber piece in G Harmonic Minor for grand piano, harpsichord pluck, strings, and basso continuo resolving to a G Major Picardy third cadence.",
    }
    for slug, spec in builtins.items():
        s = dict(spec)
        s["slug"] = slug
        s["description"] = descriptions.get(slug, "")
        out.append(s)
    return out


def build_interactive_studio_html(projects_metadata: List[Dict[str, Any]], output_html_path: Path) -> Path:
    """
    Generate an ultra-minimalist, light editorial, serif-typed HTML5 + Canvas Studio Player
    (`examples/index.html`) that works seamlessly across mobile, tablet, and desktop.
    """
    payload_json = json.dumps(projects_metadata)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Multi-Agent Band Studio: 12-TET Music Showcase</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --paper: #f8f6f1;
      --surface: #ffffff;
      --surface-alt: #f2efe9;
      --ink: #161514;
      --ink-muted: #6b665e;
      --border: #e2ddd3;
      --border-strong: #c8c1b4;
      --accent: #1e3a5f;
      --accent-soft: rgba(30, 58, 95, 0.08);
      --serif: "Newsreader", Georgia, "Times New Roman", serif;
      --mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      background: var(--paper);
      color: var(--ink);
      font-family: var(--serif);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }}
    .page {{
      max-width: 780px;
      margin: 0 auto;
      padding: 40px 20px 64px;
    }}
    @media (max-width: 600px) {{
      .page {{ padding: 24px 16px 48px; }}
    }}

    /* Editorial Masthead */
    header {{
      border-bottom: 1px solid var(--border-strong);
      padding-bottom: 20px;
      margin-bottom: 28px;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      flex-wrap: wrap;
      gap: 12px;
    }}
    .eyebrow {{
      font-family: var(--mono);
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: var(--ink-muted);
      margin-bottom: 6px;
    }}
    h1 {{
      font-size: clamp(1.65rem, 3.5vw, 2.2rem);
      font-weight: 500;
      letter-spacing: -0.02em;
      line-height: 1.15;
    }}
    .masthead-meta {{
      font-family: var(--mono);
      font-size: 0.75rem;
      color: var(--ink-muted);
    }}

    /* Now Playing Card */
    .player-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 24px;
      margin-bottom: 24px;
    }}
    @media (max-width: 600px) {{
      .player-card {{ padding: 18px 16px; }}
    }}
    .track-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 14px;
    }}
    .track-kicker {{
      font-family: var(--mono);
      font-size: 0.72rem;
      color: var(--ink-muted);
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 4px;
    }}
    .track-title {{
      font-size: clamp(1.35rem, 2.8vw, 1.7rem);
      font-weight: 500;
      letter-spacing: -0.015em;
      line-height: 1.2;
    }}
    .track-desc {{
      font-size: 0.98rem;
      color: var(--ink-muted);
      margin-bottom: 18px;
      font-style: italic;
    }}
    .specs-row {{
      display: flex;
      gap: 14px;
      flex-wrap: wrap;
      font-family: var(--mono);
      font-size: 0.74rem;
      color: var(--ink-muted);
      padding-bottom: 18px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 18px;
    }}
    .specs-row span strong {{
      color: var(--ink);
      font-weight: 500;
    }}

    /* Transport & Waveform Scrubber */
    .transport {{
      display: flex;
      align-items: center;
      gap: 14px;
      margin-bottom: 16px;
    }}
    .play-btn {{
      appearance: none;
      width: 44px;
      height: 44px;
      min-width: 44px;
      border-radius: 50%;
      border: 1px solid var(--ink);
      background: var(--ink);
      color: var(--surface);
      font-size: 0.95rem;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      transition: transform 0.12s ease, background 0.12s ease;
    }}
    .play-btn:hover {{ background: var(--accent); border-color: var(--accent); }}
    .play-btn:active {{ transform: scale(0.96); }}
    .scrubber-wrap {{
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    #waveform-canvas {{
      width: 100%;
      height: 48px;
      display: block;
      cursor: pointer;
      touch-action: none;
    }}
    .time-row {{
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 0.72rem;
      color: var(--ink-muted);
    }}

    /* Subtle Active Band Agent Pills */
    .band-strip {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }}
    .band-label {{
      font-family: var(--mono);
      font-size: 0.7rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--ink-muted);
      margin-right: 4px;
    }}
    .agent-pill {{
      font-family: var(--mono);
      font-size: 0.72rem;
      padding: 3px 9px;
      border-radius: 999px;
      border: 1px solid var(--border);
      color: var(--ink-muted);
      background: transparent;
      transition: all 0.12s ease;
    }}
    .agent-pill.active {{
      border-color: var(--ink);
      background: var(--ink);
      color: var(--surface);
    }}

    /* Collapsible Technical Drawer */
    .drawer-bar {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 16px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }}
    .drawer-btn {{
      appearance: none;
      background: transparent;
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 6px 11px;
      font-family: var(--mono);
      font-size: 0.73rem;
      color: var(--ink-muted);
      cursor: pointer;
      transition: all 0.12s ease;
    }}
    .drawer-btn:hover {{ border-color: var(--ink); color: var(--ink); }}
    .drawer-btn.open {{
      background: var(--surface-alt);
      border-color: var(--ink);
      color: var(--ink);
      font-weight: 500;
    }}
    .drawer-panel {{
      display: none;
      margin-top: 16px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
    }}
    .drawer-panel.open {{ display: block; }}

    .chord-strip {{
      display: flex;
      gap: 6px;
      overflow-x: auto;
      padding-bottom: 10px;
      margin-bottom: 10px;
    }}
    .chord-pill {{
      font-family: var(--mono);
      font-size: 0.73rem;
      padding: 4px 9px;
      border: 1px solid var(--border);
      border-radius: 4px;
      background: var(--paper);
      white-space: nowrap;
      cursor: pointer;
    }}
    .chord-pill.current {{
      border-color: var(--ink);
      background: var(--ink);
      color: var(--surface);
    }}
    #piano-roll-canvas {{
      width: 100%;
      height: 190px;
      display: block;
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: 4px;
      cursor: pointer;
    }}
    .roll-legend {{
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      margin-top: 8px;
      font-family: var(--mono);
      font-size: 0.7rem;
      color: var(--ink-muted);
    }}
    .legend-dot {{
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      margin-right: 5px;
    }}
    pre.editorial-pre {{
      font-family: var(--mono);
      font-size: 0.74rem;
      line-height: 1.55;
      background: var(--paper);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 14px;
      overflow-x: auto;
      white-space: pre-wrap;
      max-height: 360px;
      color: var(--ink);
    }}
    .analysis-img {{
      width: 100%;
      border: 1px solid var(--border);
      border-radius: 4px;
      margin-top: 12px;
    }}
    .dl-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
      gap: 10px;
    }}
    .dl-link {{
      display: block;
      text-decoration: none;
      font-family: var(--mono);
      font-size: 0.75rem;
      color: var(--ink);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 10px 12px;
      background: var(--paper);
      transition: border-color 0.12s ease;
    }}
    .dl-link:hover {{ border-color: var(--ink); background: var(--surface-alt); }}
    .dl-sub {{
      display: block;
      font-size: 0.66rem;
      color: var(--ink-muted);
      margin-top: 2px;
    }}

    /* Tracklist */
    .section-heading {{
      font-family: var(--mono);
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: var(--ink-muted);
      margin-bottom: 10px;
    }}
    .tracklist {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      overflow: hidden;
    }}
    .track-row {{
      display: grid;
      grid-template-columns: 36px 1fr auto;
      align-items: center;
      gap: 12px;
      padding: 14px 18px;
      border-bottom: 1px solid var(--border);
      cursor: pointer;
      transition: background 0.12s ease;
    }}
    .track-row:last-child {{ border-bottom: none; }}
    .track-row:hover {{ background: var(--paper); }}
    .track-row.active {{ background: var(--surface-alt); }}
    .row-num {{
      font-family: var(--mono);
      font-size: 0.78rem;
      color: var(--ink-muted);
    }}
    .row-main {{ min-width: 0; }}
    .row-title {{
      font-size: 1.05rem;
      font-weight: 500;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .row-sub {{
      font-family: var(--mono);
      font-size: 0.72rem;
      color: var(--ink-muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .row-meta {{
      font-family: var(--mono);
      font-size: 0.74rem;
      color: var(--ink-muted);
      text-align: right;
      white-space: nowrap;
    }}
    @media (max-width: 520px) {{
      .track-row {{ padding: 12px 14px; gap: 10px; }}
      .row-meta {{ display: none; }}
    }}

    footer {{
      margin-top: 32px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      font-family: var(--mono);
      font-size: 0.72rem;
      color: var(--ink-muted);
    }}
  </style>
</head>
<body>
  <div class="page">
    <header>
      <div>
        <div class="eyebrow">12-TET Multi-Agent Studio</div>
        <h1>Band &amp; Conductor Showcase</h1>
      </div>
      <div class="masthead-meta" id="catalog-count">6 Compositions</div>
    </header>

    <main>
      <section class="player-card" aria-label="Audio Player">
        <div class="track-header">
          <div>
            <div class="track-kicker" id="cur-genre">Genre</div>
            <h2 class="track-title" id="cur-title">Select a Track</h2>
          </div>
        </div>
        <p class="track-desc" id="cur-desc"></p>
        <div class="specs-row" id="cur-specs"></div>

        <div class="transport">
          <button class="play-btn" id="play-toggle-btn" aria-label="Play or Pause">&#9654;</button>
          <div class="scrubber-wrap">
            <canvas id="waveform-canvas" width="680" height="48" aria-label="Track Waveform Scrubber"></canvas>
            <div class="time-row">
              <span id="time-elapsed">0:00</span>
              <span id="beat-counter">Bar 1 / Beat 0.0</span>
              <span id="time-total">0:00</span>
            </div>
          </div>
        </div>

        <audio id="audio-player" preload="metadata"></audio>

        <div class="band-strip" id="band-strip"></div>

        <div class="drawer-bar">
          <button class="drawer-btn" data-tab="roll" onclick="toggleDrawer('roll', this)">Piano Roll</button>
          <button class="drawer-btn" data-tab="conductor" onclick="toggleDrawer('conductor', this)">Conductor Notes</button>
          <button class="drawer-btn" data-tab="sheet" onclick="toggleDrawer('sheet', this)">Sheet &amp; Analysis</button>
          <button class="drawer-btn" data-tab="downloads" onclick="toggleDrawer('downloads', this)">Downloads</button>
        </div>

        <div class="drawer-panel" id="panel-roll">
          <div class="chord-strip" id="chord-strip"></div>
          <canvas id="piano-roll-canvas" width="720" height="190"></canvas>
          <div class="roll-legend" id="roll-legend"></div>
        </div>

        <div class="drawer-panel" id="panel-conductor">
          <pre class="editorial-pre" id="rehearsal-box"></pre>
        </div>

        <div class="drawer-panel" id="panel-sheet">
          <pre class="editorial-pre" id="abc-box"></pre>
          <img id="analysis-img" class="analysis-img" alt="4-Panel Acoustic Analysis" loading="lazy" />
        </div>

        <div class="drawer-panel" id="panel-downloads">
          <div class="dl-grid" id="dl-links"></div>
        </div>
      </section>

      <div class="section-heading">Repertoire</div>
      <section class="tracklist" id="track-list" aria-label="Tracklist"></section>
    </main>

    <footer>
      <span>Standard 12-TET (A4 = 440 Hz)</span>
      <span>44.1 kHz Stereo Synthesis, MIDI, ABC, MusicXML</span>
    </footer>
  </div>

  <script>
    const PROJECTS = {payload_json};
    let currentIdx = 0;
    let openTab = null;

    const audioEl = document.getElementById("audio-player");
    const playBtn = document.getElementById("play-toggle-btn");
    const waveCanvas = document.getElementById("waveform-canvas");
    const waveCtx = waveCanvas.getContext("2d");
    const rollCanvas = document.getElementById("piano-roll-canvas");
    const rollCtx = rollCanvas.getContext("2d");

    function fmtTime(sec) {{
      if (!isFinite(sec) || sec < 0) return "0:00";
      const m = Math.floor(sec / 60);
      const s = Math.floor(sec % 60);
      return m + ":" + String(s).padStart(2, "0");
    }}

    window.toggleDrawer = function(tabName, btnEl) {{
      const panels = ["roll", "conductor", "sheet", "downloads"];
      if (openTab === tabName) {{
        openTab = null;
      }} else {{
        openTab = tabName;
      }}
      panels.forEach(t => {{
        document.getElementById("panel-" + t).classList.toggle("open", openTab === t);
      }});
      document.querySelectorAll(".drawer-btn").forEach(b => {{
        b.classList.toggle("open", b.dataset.tab === openTab);
      }});
      if (openTab === "roll") drawPianoRoll();
    }};

    function togglePlay() {{
      if (audioEl.paused) {{
        audioEl.play().catch(() => {{}});
      }} else {{
        audioEl.pause();
      }}
    }}

    playBtn.addEventListener("click", togglePlay);
    audioEl.addEventListener("play", () => {{ playBtn.innerHTML = "&#10074;&#10074;"; }});
    audioEl.addEventListener("pause", () => {{ playBtn.innerHTML = "&#9654;"; }});
    audioEl.addEventListener("ended", () => {{ playBtn.innerHTML = "&#9654;"; }});

    document.addEventListener("keydown", (e) => {{
      if (e.code === "Space" && e.target.tagName !== "BUTTON" && e.target.tagName !== "A") {{
        e.preventDefault();
        togglePlay();
      }}
    }});

    function seekFromPointer(clientX, canvasEl) {{
      const p = PROJECTS[currentIdx];
      const rect = canvasEl.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
      const dur = isFinite(audioEl.duration) && audioEl.duration > 0 ? audioEl.duration : p.qa.duration_sec;
      audioEl.currentTime = ratio * dur;
      drawFrame();
    }}

    waveCanvas.addEventListener("click", (e) => seekFromPointer(e.clientX, waveCanvas));
    rollCanvas.addEventListener("click", (e) => {{
      const p = PROJECTS[currentIdx];
      const rect = rollCanvas.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const beatSec = (ratio * p.total_beats * 60.0) / p.bpm;
      audioEl.currentTime = beatSec;
      drawFrame();
    }});

    window.seekToBeat = function(beat) {{
      const p = PROJECTS[currentIdx];
      audioEl.currentTime = (beat * 60.0) / p.bpm;
      drawFrame();
    }};

    function buildWaveBins(p, numBins) {{
      const bins = new Array(numBins).fill(0.12);
      const total = Math.max(1, p.total_beats);
      for (const n of p.notes) {{
        const b0 = Math.floor((n.start / total) * numBins);
        const b1 = Math.min(numBins - 1, Math.floor(((n.start + n.dur) / total) * numBins));
        const amp = (n.vel / 127.0) * 0.35;
        for (let b = Math.max(0, b0); b <= b1; b++) {{
          bins[b] = Math.min(1.0, bins[b] + amp);
        }}
      }}
      return bins;
    }}

    function selectTrack(idx, autoplay = false) {{
      currentIdx = idx;
      const p = PROJECTS[idx];
      p._waveBins = p._waveBins || buildWaveBins(p, 96);

      document.querySelectorAll(".track-row").forEach((el, i) => {{
        el.classList.toggle("active", i === idx);
      }});

      document.getElementById("cur-genre").textContent = p.genre;
      document.getElementById("cur-title").textContent = p.title;
      document.getElementById("cur-desc").textContent = p.description;
      document.getElementById("time-total").textContent = fmtTime(p.qa.duration_sec);

      const reh = p.rehearsal || {{}};
      const synergyText = reh.final_synergy_score !== undefined
        ? `<span>Synergy: <strong>${{reh.initial_synergy_score}} -> ${{reh.final_synergy_score}}/100</strong></span>`
        : "";

      document.getElementById("cur-specs").innerHTML = `
        <span>Key: <strong>${{p.key}} ${{p.scale}}</strong></span>
        <span>Tempo: <strong>${{p.bpm}} BPM</strong></span>
        <span>Notes: <strong>${{p.qa.total_notes}}</strong></span>
        <span>Peak: <strong>${{p.qa.peak_dbfs}} dBFS</strong></span>
        ${{synergyText}}
      `;

      // Band agent pills
      const tracks = Object.keys(p.track_colors);
      document.getElementById("band-strip").innerHTML =
        `<span class="band-label">Ensemble</span>` +
        tracks.map(t => `<span class="agent-pill" id="pill-${{t}}">${{t}}</span>`).join("");

      audioEl.src = p.rel_audio;
      playBtn.innerHTML = "&#9654;";
      document.getElementById("analysis-img").src = p.rel_png;

      document.getElementById("dl-links").innerHTML = `
        <a class="dl-link" href="${{p.rel_mp3}}" download>MP3 Audio<span class="dl-sub">192 kbps Stereo</span></a>
        <a class="dl-link" href="${{p.rel_mid}}" download>Standard MIDI<span class="dl-sub">Multi-track .mid</span></a>
        <a class="dl-link" href="${{p.rel_abc}}" download>ABC Notation<span class="dl-sub">Lead sheet .abc</span></a>
        <a class="dl-link" href="${{p.rel_xml}}" download>MusicXML<span class="dl-sub">Score .musicxml</span></a>
        <a class="dl-link" href="${{p.rel_score}}" download>Score Spec<span class="dl-sub">Declarative .json</span></a>
        <a class="dl-link" href="${{p.rel_rehearsal}}" download>Rehearsal Log<span class="dl-sub">Agent &amp; Conductor .json</span></a>
      `;

      document.getElementById("roll-legend").innerHTML = tracks.map(t =>
        `<span><i class="legend-dot" style="background:${{p.track_colors[t]}}"></i>${{t}}</span>`
      ).join("");

      document.getElementById("chord-strip").innerHTML = p.chords.map((c, cIdx) => `
        <div class="chord-pill" id="chord-pill-${{cIdx}}" onclick="seekToBeat(${{c.start_beat}})">${{c.symbol}}</div>
      `).join("");

      document.getElementById("abc-box").textContent = p.abc_text;

      // Conductor & Band Listening Logs
      let rehLines = [];
      (reh.band_roster || []).forEach(r => {{
        rehLines.push(`[${{r.agent}}] ${{r.role}}`);
      }});
      if (p.llm_transcript && p.llm_transcript.conductor_feedback) {{
        const cf = p.llm_transcript.conductor_feedback;
        rehLines.push("\\nConductor Take 1 Assessment:\\n" + cf.overall_assessment);
      }}
      (reh.takes || []).forEach(tk => {{
        rehLines.push(`\\nTake ${{tk.take_number}} (Synergy ${{tk.overall_synergy_score}}/100) | Pocket ${{tk.kick_bass_pocket_score}}% | Separation ${{tk.vocal_lead_separation_score}}% | Consonance ${{tk.harmonic_consonance_score}}%`);
        (tk.listening_logs || []).forEach(lg => {{
          rehLines.push(`  - ${{lg.listener_agent}} -> ${{lg.target_agent}}: ${{lg.adaptation}}`);
        }});
        rehLines.push(`  Conductor: ${{tk.conductor_summary}}`);
      }});
      document.getElementById("rehearsal-box").textContent = rehLines.join("\\n");

      if (autoplay) {{
        audioEl.play().catch(() => {{}});
      }}
      drawFrame();
    }}

    function renderTracklist() {{
      document.getElementById("catalog-count").textContent = `${{PROJECTS.length}} Compositions`;
      const list = document.getElementById("track-list");
      list.innerHTML = PROJECTS.map((p, idx) => `
        <div class="track-row ${{idx === 0 ? 'active' : ''}}" onclick="selectTrack(${{idx}}, true)">
          <div class="row-num">${{String(idx + 1).padStart(2, '0')}}</div>
          <div class="row-main">
            <div class="row-title">${{p.title}}</div>
            <div class="row-sub">${{p.genre}}</div>
          </div>
          <div class="row-meta">${{p.key}} ${{p.scale}} · ${{p.bpm}} BPM · ${{fmtTime(p.qa.duration_sec)}}</div>
        </div>
      `).join("");
    }}

    function drawWaveform(p, progress) {{
      const w = waveCanvas.width;
      const h = waveCanvas.height;
      waveCtx.clearRect(0, 0, w, h);
      const bins = p._waveBins || [];
      const n = bins.length;
      if (!n) return;
      const barW = w / n;
      for (let i = 0; i < n; i++) {{
        const bh = Math.max(4, bins[i] * (h - 8));
        const x = i * barW;
        const y = (h - bh) / 2;
        const played = (i / n) <= progress;
        waveCtx.fillStyle = played ? "#161514" : "#d5cfc3";
        waveCtx.fillRect(x, y, Math.max(1.5, barW - 2), bh);
      }}
    }}

    function drawPianoRoll() {{
      if (openTab !== "roll") return;
      const p = PROJECTS[currentIdx];
      const curSec = audioEl.currentTime || 0;
      const curBeat = (curSec * p.bpm) / 60.0;
      const w = rollCanvas.width;
      const h = rollCanvas.height;

      rollCtx.fillStyle = "#f8f6f1";
      rollCtx.fillRect(0, 0, w, h);

      const minPitch = p.min_pitch - 2;
      const maxPitch = p.max_pitch + 2;
      const pitchSpan = Math.max(12, maxPitch - minPitch);
      const totalBeats = p.total_beats;

      rollCtx.strokeStyle = "#e2ddd3";
      rollCtx.lineWidth = 1;
      for (let b = 0; b <= totalBeats; b += 4) {{
        const x = (b / totalBeats) * w;
        rollCtx.beginPath();
        rollCtx.moveTo(x, 0);
        rollCtx.lineTo(x, h);
        rollCtx.stroke();
      }}

      for (const n of p.notes) {{
        const x = (n.start / totalBeats) * w;
        const nw = Math.max(2, (n.dur / totalBeats) * w);
        const y = h - ((n.pitch - minPitch) / pitchSpan) * (h - 16) - 8;
        const nh = Math.max(3, (h - 16) / pitchSpan);
        const isPlaying = curBeat >= n.start && curBeat <= (n.start + n.dur);
        rollCtx.fillStyle = isPlaying ? "#161514" : (p.track_colors[n.track] || "#1e3a5f");
        rollCtx.globalAlpha = isPlaying ? 1.0 : 0.72;
        rollCtx.fillRect(x, y - nh / 2, nw, nh);
      }}
      rollCtx.globalAlpha = 1.0;

      const playX = Math.min(w, (curBeat / totalBeats) * w);
      rollCtx.strokeStyle = "#161514";
      rollCtx.lineWidth = 1.5;
      rollCtx.beginPath();
      rollCtx.moveTo(playX, 0);
      rollCtx.lineTo(playX, h);
      rollCtx.stroke();
    }}

    function drawFrame() {{
      const p = PROJECTS[currentIdx];
      const curSec = audioEl.currentTime || 0;
      const dur = isFinite(audioEl.duration) && audioEl.duration > 0 ? audioEl.duration : p.qa.duration_sec;
      const progress = Math.max(0, Math.min(1, curSec / Math.max(0.1, dur)));
      const curBeat = (curSec * p.bpm) / 60.0;

      document.getElementById("time-elapsed").textContent = fmtTime(curSec);
      document.getElementById("beat-counter").textContent = `Bar ${{Math.floor(curBeat / 4) + 1}} / Beat ${{curBeat.toFixed(1)}}`;

      drawWaveform(p, progress);

      // Highlight active band agent pills
      const activeTracks = new Set();
      if (!audioEl.paused || curSec > 0.05) {{
        for (const n of p.notes) {{
          if (curBeat >= n.start && curBeat <= n.start + n.dur + 0.1) {{
            activeTracks.add(n.track);
          }}
        }}
      }}
      Object.keys(p.track_colors).forEach(t => {{
        const pill = document.getElementById("pill-" + t);
        if (pill) pill.classList.toggle("active", activeTracks.has(t));
      }});

      if (openTab === "roll") {{
        p.chords.forEach((c, idx) => {{
          const el = document.getElementById(`chord-pill-${{idx}}`);
          if (el) el.classList.toggle("current", curBeat >= c.start_beat && curBeat < (c.start_beat + c.duration_beats));
        }});
        drawPianoRoll();
      }}

      if (!audioEl.paused) {{
        requestAnimationFrame(drawFrame);
      }}
    }}

    audioEl.addEventListener("play", () => requestAnimationFrame(drawFrame));
    renderTracklist();
    selectTrack(0);
  </script>
</body>
</html>
"""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)
    output_html_path.write_text(html, encoding="utf-8")
    return output_html_path


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Build portfolio examples and interactive web demo")
    parser.add_argument("--html-only", action="store_true", help="Rebuild examples/index.html using existing rendered QA/rehearsal JSONs")
    args = parser.parse_args()

    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    scores = get_portfolio_scores()

    # Include 06_after_hours_agent_band if generated by band_workflow.py
    live_band_spec_path = EXAMPLES_DIR / "06_after_hours_agent_band" / "06_after_hours_agent_band_score.json"
    if live_band_spec_path.exists():
        live_spec = json.loads(live_band_spec_path.read_text(encoding="utf-8"))
        live_spec["slug"] = "06_after_hours_agent_band"
        scores.append(live_spec)

    # Editorial muted palette for piano roll
    palette = ["#1e3a5f", "#8b3a3a", "#2f6b4f", "#7c5c20", "#554270", "#3a6b7c"]

    projects_metadata: List[Dict[str, Any]] = []

    for spec in scores:
        slug = spec["slug"]
        proj_dir = EXAMPLES_DIR / slug
        qa_path = proj_dir / f"{slug}_qa_report.json"
        reh_path = proj_dir / f"{slug}_rehearsal.json"

        if args.html_only and qa_path.exists() and reh_path.exists():
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
            notes, chords, track_configs, rehearsal_report = run_band_rehearsal(spec, num_takes=2)
        else:
            print(f"Rendering portfolio project: {spec['title']} ({slug})...")
            qa = build_track_bundle(
                spec=spec,
                out_dir=proj_dir,
                slug=slug,
            )
            notes, chords, track_configs, rehearsal_report = run_band_rehearsal(spec, num_takes=2)
        track_names = list(dict.fromkeys(n.track for n in notes))
        track_colors = {t: palette[i % len(palette)] for i, t in enumerate(track_names)}
        all_pitches = [n.pitch for n in notes] or [36, 84]
        total_beats = max((n.end_beat for n in notes), default=16.0)

        abc_path = proj_dir / f"{slug}.abc"
        abc_text = abc_path.read_text(encoding="utf-8") if abc_path.exists() else ""

        rel_mp3 = f"{slug}/{slug}.mp3"
        rel_wav = f"{slug}/{slug}.wav"
        has_mp3 = (proj_dir / f"{slug}.mp3").exists()

        projects_metadata.append({
            "slug": slug,
            "title": spec["title"],
            "genre": spec.get("genre", ""),
            "description": spec.get("description", ""),
            "key": spec["key"],
            "scale": spec["scale"].replace("_", " ").title(),
            "bpm": spec["bpm"],
            "total_beats": total_beats,
            "min_pitch": min(all_pitches),
            "max_pitch": max(all_pitches),
            "track_colors": track_colors,
            "qa": qa,
            "rehearsal": rehearsal_report,
            "llm_transcript": spec.get("llm_band_transcript"),
            "abc_text": abc_text,
            "rel_audio": rel_mp3 if has_mp3 else rel_wav,
            "rel_wav": rel_wav,
            "rel_mp3": rel_mp3 if has_mp3 else rel_wav,
            "rel_mid": f"{slug}/{slug}.mid",
            "rel_abc": f"{slug}/{slug}.abc",
            "rel_xml": f"{slug}/{slug}.musicxml",
            "rel_score": f"{slug}/{slug}_score.json",
            "rel_rehearsal": f"{slug}/{slug}_rehearsal.json",
            "rel_png": f"{slug}/{slug}_analysis.png",
            "chords": [
                {
                    "symbol": c.symbol,
                    "start_beat": round(c.start_beat, 2),
                    "duration_beats": round(c.duration_beats, 2),
                }
                for c in chords
            ],
            "notes": [
                {
                    "pitch": n.pitch,
                    "start": round(n.start_beat, 3),
                    "dur": round(n.duration_beats, 3),
                    "vel": n.velocity,
                    "track": n.track,
                }
                for n in notes
            ],
        })

    html_path = build_interactive_studio_html(projects_metadata, EXAMPLES_DIR / "index.html")
    summary_path = EXAMPLES_DIR / "catalog_summary.json"
    summary_path.write_text(
        json.dumps([p["qa"] for p in projects_metadata], indent=2),
        encoding="utf-8",
    )
    print(f"All {len(projects_metadata)} portfolio examples and studio UI generated at: {html_path}")


if __name__ == "__main__":
    main()
