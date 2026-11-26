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

## Core Commands (Run from Repository Root)

1. **Compile, Rehearse & Master a Score JSON**:
   ```bash
   python .agents/skills/music-generation/scripts/compose_cli.py --spec <path_to_score.json> --out-dir <output_dir> --slug <track_slug>
   ```
2. **Rebuild All Portfolio Examples & Interactive Studio Player (`examples/index.html`)**:
   ```bash
   python .agents/skills/music-generation/scripts/build_examples.py
   ```
3. **Run Automated Verification Tests**:
   ```bash
   pytest -v
   ```

## Multi-Agent Band Workflow (Claude Code / Codex / Gemini)

When composing a new piece as a multi-agent band:
0. **ConductorAgent (`band-conductor`) — Phase 0 Initial Plan**: Assesses the initial task/style (e.g., Baroque fugue, Classical quartet, Romantic orchestral, or contemporary song) and crafts a `ConductorInitialPlan` containing the key chord progression, song flow & format (e.g., `Intro / Verse / Pre-Chorus / Chorus / Bridge / Outro`, fugue/sonata form, or through-composed), section repetition/vocal recurrence rules (e.g., Choruses repeating the core vocal hook with subtle variation, Pre-Choruses recurring consistently, Bridges contrasting, or classical/baroque thematic recurrence), and initial stylistic adjustments (such as instructing agents to stay in counterpoint).
1. **HarmonyKeysAgent (`band-keyboardist`)**: Establishes the 12-TET key, scale, tempo, and chord progression across sections following the Conductor's format and voice-leading directives.
2. **DrummerAgent (`band-drummer`)**: Listens to the section structure and chord downbeats to design the drum groove (`synthwave` or `lofi_chillhop`) and kick accents (when percussion applies).
3. **BassistAgent (`band-bassist`)**: Listens to the Drummer's kick pattern and Keyboardist's chord roots to lock the bassline (`driving_16th`, `walking_jazz`, `boom_bap`, `baroque_continuo`, or `sub_drone`) into the pocket.
4. **VocalistAgent (`band-vocalist`)**: Listens to the active chords and groove to compose a 12-TET vocal formant melody (`vocal_lead` or `vocal_choir`) with vowel articulations (`"ah"`, `"oh"`, `"eh"`, `"ee"`, `"oo"`) and 1–2 beat breathing gaps at phrase ends.
5. **LeadSoloistAgent (`band-soloist`)**: Listens to the Vocalist's note timings and composes call-and-response counter-melodies in the vocal breathing gaps.
6. **ConductorAgent (`band-conductor`) — Take Audition**: Auditions Take 1 via `band_agents.py`, checks Kick-Bass Pocket Lock, Vocal-Lead Separation, Harmonic Consonance, and Spectral Balance, and issues feedback for Take 2.

See `.agents/skills/music-generation/references/score_dsl_schema.md` and `.agents/skills/music-generation/references/instruments_and_mixing.md` for full schema details.
