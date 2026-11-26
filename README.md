# Multi-Agent Band & Conductor 12-TET Music Generation Skill

A complete multi-agent 12-TET music composition, rehearsal, synthesis, and mastering studio packaged in the universal `SKILL.md` and subagent formats for **Claude Code**, **OpenAI Codex**, and **Gemini / Google Antigravity**.

---

## Multi-Agent Band & Conductor Architecture (`band_agents.py`)

Instead of generating tracks in isolation, each musical part is performed by a dedicated **Band Member Agent** connected to a shared acoustic & symbolic listening bus (`BandSharedBus`), supervised by a **`ConductorAgent`** across multiple rehearsal takes:

```text
                  ┌──────────────────────────────────────────┐
                  │             ConductorAgent               │
                  │  Auditions full mix & individual stems   │
                  │  Scores pocket, separation & consonance  │
                  │  Gives targeted feedback for Take 2      │
                  └────────────────────┬─────────────────────┘
                                       │ Feedback Directives
       ┌───────────────┬───────────────┼───────────────┬───────────────┐
       ▼               ▼               ▼               ▼               ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│HarmonyKeys  │ │DrummerAgent │ │BassistAgent │ │VocalistAgent│ │LeadSoloist  │
│Agent        │─▶  Groove &   │─▶ Listens to  │─▶ Listens to  │─▶ Listens to  │
│Voice-led    │ │  Kick Stems │ │ Kick Onsets │ │ Chords &    │ │ Vocalist    │
│12-TET Chords│ │  & Fills    │ │ & Roots     │ │ Sings Vowels│ │ Call & Resp │
└─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘
```

1. **`HarmonyKeysAgent` (`band-keyboardist`)**: Solves smooth 4-voice chord progressions via dynamic programming (avoiding parallel 5ths/8ves), stays above `180 Hz` to leave room for the Bassist, and inverts top chord tones below the active vocal melody.
2. **`DrummerAgent` (`band-drummer`)**: Tracks section boundaries (`Intro`, `Verse`, `Chorus`) and chord downbeats to lay down the groove and transition fills.
3. **`BassistAgent` (`band-bassist`)**: Runs low-band (`40–130 Hz`) onset detection on the Drummer's rendered 44.1 kHz audio stem to lock bass attacks and velocity accents directly to the kick drum transients while tracking chord roots and fifths.
4. **`VocalistAgent` (`band-vocalist`)**: Listens to the active chords and groove to sing 12-TET vocal melodies using the **Vocal Formant Synthesizer** (`vocal_lead` and `vocal_choir`, filtering a glottal pulse source with vibrato and breath aspiration through parallel vowel formant cavities for `"ah"`, `"oh"`, `"eh"`, `"ee"`, `"oo"`).
5. **`LeadSoloistAgent` (`band-soloist`)**: Monitors the Vocalist's 16th-note occupancy grid to play **call-and-response** counter-melodies and turnaround fills in the vocal breathing gaps, ducking register and velocity while the Vocalist sings.
6. **`ConductorAgent` (`band-conductor`)**: Auditions every rehearsal take, evaluates 5 ensemble synergy metrics (`Kick-Bass Pocket Lock`, `Vocal-Lead Separation`, `Harmonic Consonance`, `Spectral Balance`, and `Section Dynamic Contrast`), and issues targeted feedback for Take 2 (logged in `<slug>_rehearsal.json`).

---

## Cross-Platform Compatibility (Claude Code, Codex, Gemini / Antigravity)

| Platform | Skill Location | Subagents / Commands | Root Instructions |
| :--- | :--- | :--- | :--- |
| **Claude Code** | [`.claude/skills/music-generation/SKILL.md`](.claude/skills/music-generation/SKILL.md) | [`.claude/agents/band-*.md`](.claude/agents/) · [`.claude/commands/compose-music.md`](.claude/commands/compose-music.md) | [`CLAUDE.md`](CLAUDE.md) |
| **OpenAI Codex** | [`.codex/skills/music-generation/SKILL.md`](.codex/skills/music-generation/SKILL.md) · [`.agents/skills/music-generation/SKILL.md`](.agents/skills/music-generation/SKILL.md) | Multi-agent protocol in `AGENTS.md` | [`AGENTS.md`](AGENTS.md) |
| **Gemini / Antigravity** | [`.agents/skills/music-generation/SKILL.md`](.agents/skills/music-generation/SKILL.md) | [`.agents/agents/band-*.md`](.agents/agents/) · [`band_workflow.py`](.agents/skills/music-generation/scripts/band_workflow.py) (`run_workflow`) | [`GEMINI.md`](GEMINI.md) · [`AGENTS.md`](AGENTS.md) |

---

## Showcase Examples (`examples/`)

Open **[examples/index.html](examples/index.html)** in any browser for the interactive WebAudio Studio Player featuring:
- Live synchronized multi-track Piano Roll canvas & real-time WebAudio FFT spectrum analyzer
- **Multi-Agent Band Listening Logs & Conductor Feedback Transcript** showing Take 1 vs. Take 2 synergy scores and exact agent adaptations
- Downloadable `.wav`, `.mp3`, `.mid`, `.abc`, `.musicxml`, `_score.json`, and `_rehearsal.json` files

| # | Track Title | Genre | Key & Scale | Tempo | Folder |
| :- | :--- | :--- | :--- | :--- | :--- |
| **01** | **Neon Horizon** | Synthwave / Outrun | D Natural Minor | 116 BPM | [`examples/01_neon_horizon_synthwave/`](examples/01_neon_horizon_synthwave/) |
| **02** | **Rain on 4th Street** | Lo-Fi Jazz Hop (Vocal & Guitar Call-Response) | F Major (Swung) | 84 BPM | [`examples/02_rain_on_4th_lofi_jazz/`](examples/02_rain_on_4th_lofi_jazz/) |
| **03** | **Starlight Overture** | Cinematic Piano, Choir & Strings | C Lydian | 92 BPM | [`examples/03_starlight_overture_cinematic/`](examples/03_starlight_overture_cinematic/) |
| **04** | **Emerald Citadel** | Upbeat Adventure VGM / Synth Pop | E Natural Minor | 132 BPM | [`examples/04_emerald_citadel_chiptune_vgm/`](examples/04_emerald_citadel_chiptune_vgm/) |
| **05** | **Chaconne in G Minor** | Baroque Chamber Counterpoint | G Harmonic Minor | 96 BPM | [`examples/05_baroque_chaconne_g_minor/`](examples/05_baroque_chaconne_g_minor/) |
| **06** | **After Hours Ensemble** | Live Multi-LLM-Agent Band Jam | A Natural Minor | 112 BPM | [`examples/06_after_hours_agent_band/`](examples/06_after_hours_agent_band/) |

---

## Quick Usage

```bash
# Rehearse & render all showcase compositions + interactive WebAudio studio UI
python .agents/skills/music-generation/scripts/build_examples.py

# Compile & rehearse a custom JSON Score Specification through the Multi-Agent Band
python .agents/skills/music-generation/scripts/compose_cli.py \
  --spec examples/02_rain_on_4th_lofi_jazz/02_rain_on_4th_lofi_jazz_score.json \
  --out-dir examples/custom_render \
  --slug my_custom_track

# Run the automated test suite
pytest -v
```
