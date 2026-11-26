---
name: music-generation
description: >-
  Composes, rehearses, synthesizes, mixes, and exports complete multi-track
  music using a Multi-Agent Band & Conductor architecture. Separate
  band member agents (Keyboardist, Drummer, Bassist, Lead Vocalist, Lead
  Soloist, Arpeggiator) listen to each other's rendered audio stems and note
  timelines, while a Conductor Agent auditions each rehearsal take and gives
  targeted feedback. Generates mastered stereo WAV and MP3 audio, Standard
  MIDI (.mid), ABC notation (.abc), MusicXML (.musicxml), rehearsal transcripts
  (_rehearsal.json), and 4-panel visual analysis dashboards (_analysis.png).
  Compatible with Claude Code, OpenAI Codex, and Gemini / Antigravity.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep
---

# Multi-Agent Band & Conductor Music Generation Skill (`music-generation`)

This skill turns musical prompts or declarative JSON score specifications into full multi-track 12-TET compositions arranged, rehearsed, and mixed by an ensemble of interacting band agents under the direction of a Conductor Agent.

It is packaged in the standard `SKILL.md` format supported across **Gemini / Antigravity** (`.agents/skills/music-generation/`), **Claude Code** (`.claude/skills/music-generation/`), and **OpenAI Codex** (`.codex/skills/music-generation/`).

---

## Multi-Agent Band & Conductor Architecture

Every composition is performed across multiple rehearsal takes by 6 specialized band member agents + 1 Conductor Agent ([band_agents.py](file:///c:/Users/codr9/dev/music-skill/.agents/skills/music-generation/scripts/band_agents.py)):

1. **`HarmonyKeysAgent` (Keyboardist / Harmony)**
   - Solves smooth 4-voice chord progressions using a Viterbi voice-leading solver (avoiding parallel 5ths/8ves).
   - Listens to `BassistAgent` (to carve out low-mid mud below 180 Hz) and `VocalistAgent` (inverting top chord tones so they never cross above the active vocal melody).
2. **`DrummerAgent` (Drums & Percussion)**
   - Tracks structural section boundaries (`Intro`, `Verse`, `Chorus`, `Outro`) and chord downbeats to shape groove dynamics, hi-hat patterns, snare backbeats, and bar-boundary fills.
3. **`BassistAgent` (Synth, Upright, or Sub Bass)**
   - Performs acoustic onset detection on `DrummerAgent`'s rendered 44.1 kHz kick drum stem (`40–130 Hz` band) and locks bass note attacks and velocity accents directly to the kick drum transients while tracking `HarmonyKeysAgent`'s roots and fifths.
4. **`VocalistAgent` (Formant Vocal Lead, Choir, or Primary Melody)**
   - Listens to `HarmonyKeysAgent`'s active chord tones and `DrummerAgent`'s groove to sing 12-TET vocal melodies with vowel formants (`"ah"`, `"oh"`, `"eh"`, `"ee"`, `"oo"`) and natural breathing gaps at 2-bar/4-bar phrase turnarounds.
5. **`LeadSoloistAgent` (Guitar, Synth Lead, Vibraphone / Call-and-Response)**
   - Listens directly to `VocalistAgent`'s 16th-note occupancy grid and stem envelope to play **call-and-response** counter-melodies and fills in the vocal breathing gaps, ducking register and velocity while the vocalist is singing.
6. **`ArpTextureAgent` (Arpeggiator & Rhythmic Texture)**
   - Follows `HarmonyKeysAgent`'s chord voicings and adjusts note gate/velocity so rhythmic textures shimmer without masking vocal/lead transients.
7. **`ConductorAgent` (Initial Task Planner & Multi-Stem Audition)**
   - **Phase 0 (Initial Plan)**: Before Take 1, assesses the musical brief/genre (e.g., Baroque fugue, Classical string quartet, Romantic elegy, or contemporary song) and crafts a `ConductorInitialPlan` specifying:
     - **Key Chord Progression** per section
     - **Song Flow & Format** (e.g., Baroque fugue exposition/episodes/stretto or Sonata-Allegro vs. `Intro -> Verse -> Pre-Chorus -> Chorus -> Bridge -> Outro`, or none if through-composed)
     - **Section Repetition & Vocal Recurrence Plan** (Conductor decides how sections repeat—e.g., Choruses repeat the core vocal hook closely with subtle final-chorus variation, Pre-Choruses recur consistently, Bridges contrast, or fugue subject/theme recurrence)
     - **Initial Stylistic Directives** (e.g., "stay in strict counterpoint" for Baroque, "light Alberti accompaniment" for Classical, "sweeping cantabile phrasing" for Romantic, or "lock kick-bass pocket" for groove tracks)
   - **Take Audition**: Listens to all agents' stems and the full mix after each take, scoring:
     - **Kick-Bass Pocket Lock (%)**
     - **Vocal vs. Lead Call-and-Response Separation (%)**
     - **Harmonic & Scale Consonance (%)**
     - **Spectral & Register Balance (%)**
     - **Section Dynamic Contrast (%)**
   - Issues targeted `ConductorFeedback` directives to each band member agent for Take 2, and exports the full plan and transcript to `<slug>_rehearsal.json`.

---

## Quickstart Commands

All commands run from the workspace root (`c:\Users\codr9\dev\music-skill`):

### 1. Render All Portfolio Examples & Interactive Studio UI

```bash
python .agents/skills/music-generation/scripts/build_examples.py
```

This runs the Multi-Agent Band & Conductor rehearsal loop on all showcase tracks, exports `.wav`, `.mp3`, `.mid`, `.abc`, `.musicxml`, `_rehearsal.json`, `_qa_report.json`, and `_analysis.png`, and builds `examples/index.html`.

### 2. Compile & Rehearse Any Custom JSON Score

```bash
python .agents/skills/music-generation/scripts/compose_cli.py \
  --spec path/to/score.json \
  --out-dir output/my_band_track \
  --slug my_band_track
```

### 3. Orchestrate Separate LLM Agents for Each Band Member

- **In Gemini / Antigravity**: Run the `run_workflow` script `.agents/skills/music-generation/scripts/band_workflow.py`, which spawns separate LLM agents for `Keyboardist Agent`, `Drummer Agent`, `Bassist Agent`, `Lead Vocalist Agent`, `Lead Guitarist Agent`, and `Conductor Agent`.
- **In Claude Code**: Delegate to the dedicated band subagents in `.claude/agents/` (`band-keyboardist`, `band-drummer`, `band-bassist`, `band-vocalist`, `band-soloist`, and `band-conductor`) or run `/compose-music`.
- **In OpenAI Codex / CLI**: Follow the multi-agent rehearsal protocol in `AGENTS.md` and compile the resulting score JSON via `compose_cli.py`.

---

## Available Instruments (`dsp_synth.py`)

| Instrument ID | Synthesis Method | General MIDI Program |
| :--- | :--- | :--- |
| `vocal_lead` / `vocal` | Rosenberg glottal pulse + vibrato + 3 parallel vowel formant filters (`ah`, `eh`, `ee`, `oh`, `oo`) | `54` (Synth Voice) |
| `vocal_choir` / `choir` | Stereo multi-voice formant choir blending `ah` and `oh` vowel cavities | `52` (Choir Aahs) |
| `piano` | Multi-harmonic grand piano with velocity-sensitive partials & hammer attack | `0` (Acoustic Grand) |
| `epiano` / `rhodes` | FM electric piano with bell tine transient and stereo auto-pan tremolo | `4` (Electric Piano 1) |
| `analog_pad` / `pad` | 4-voice stereo detuned saw pad with sweeping low-pass filter envelope | `89` (Warm Pad) |
| `strings` | Lush string ensemble with slow bow attack and delayed vibrato | `48` (String Ensemble 1) |
| `polysynth` / `arp` | Punchy saw + pulse polyphonic synth keys for chords and arpeggios | `90` (Polysynth) |
| `lead_synth` / `lead` | Expressive lead synth with sub-oscillator, filter envelope, and vibrato | `81` (Saw Lead) |
| `pluck_guitar` / `harp` | Karplus-Strong physical plucked string model for guitar, harp, or harpsichord | `24` (Nylon Guitar) |
| `bell` | FM vibraphone / bell chime | `11` (Vibraphone) |
| `synth_bass` / `bass` | Punchy resonant analog bass | `38` (Synth Bass 1) |
| `sub_bass` | Deep sub bass with warm 2nd harmonic saturation | `39` (Synth Bass 2) |
| `upright_bass` | Plucked acoustic upright bass for jazz, lo-fi, and chamber music | `32` (Acoustic Bass) |
| `drums` | Multi-piece drum kit (Kick, Snare, Rimshot, Clap, Closed/Open Hats, Toms, Crash) | Channel `10` (Drums) |
