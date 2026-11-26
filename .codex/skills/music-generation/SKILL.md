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
---

# Multi-Agent Band & Conductor Music Generation Skill (`music-generation`)

This skill turns musical prompts or declarative JSON score specifications into full multi-track 12-TET compositions arranged, rehearsed, and mixed by an ensemble of interacting band agents under the direction of a Conductor Agent.

Before Take 1, the Conductor Agent (`ConductorAgent`) assesses the initial task/genre and crafts a `ConductorInitialPlan` covering the key chord progression, song flow & format (e.g., `Intro / Verse / Pre-Chorus / Chorus / Bridge`, fugue/sonata form, or through-composed), section repetition/vocal recurrence rules (e.g., Choruses repeating the core vocal hook with subtle variation, Pre-Choruses recurring consistently, Bridges contrasting), and stylistic directives (e.g., staying in strict counterpoint).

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

See `.agents/skills/music-generation/SKILL.md` and `.agents/skills/music-generation/references/score_dsl_schema.md` for full documentation.
