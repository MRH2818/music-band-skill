"""
Automated Test Suite for the Multi-Agent Band & Conductor Music Generation Skill (`music-generation`).

Verifies:
1. 12-TET Music Theory & Scale Quantization
2. Chord Parsing (Roman Numerals & Explicit Jazz/Pop Symbols) and Smooth Voice-Leading Solver
3. Arpeggiator, Bassline, Melody, and Drum Groove Generators
4. Stereo DSP Synthesis Engine including Vocal Formant Synthesizer (`synth_vocal_lead` & `synth_vocal_choir`)
5. Multi-Agent Band & Conductor Rehearsal Engine (`band_agents.py`):
   - Inter-agent stem & symbolic listening bus (`DrummerAgent`, `HarmonyKeysAgent`, `BassistAgent`, `VocalistAgent`, `LeadSoloistAgent`, `ArpTextureAgent`)
   - `ConductorAgent` multi-stem audition, feedback directives, and Take 1 -> Take 2 synergy improvement
6. Cross-Platform Compatibility for Claude Code, OpenAI Codex, and Gemini / Antigravity
7. Portfolio Examples Integrity (`examples/`)
"""

from __future__ import annotations

import json
import struct
import sys
import wave
from pathlib import Path
import numpy as np
import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = WORKSPACE_ROOT / ".agents" / "skills" / "music-generation" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from music_engine import (
    NoteEvent,
    euclidean_rhythm,
    generate_arpeggio,
    generate_bassline,
    generate_drum_groove,
    get_scale_pitches,
    midi_to_freq,
    midi_to_note_name,
    note_name_to_midi,
    parse_chord_symbol,
    quantize_to_scale,
    scale_degree_to_midi,
    voice_lead_progression,
    voice_transition_cost,
)
from dsp_synth import (
    SAMPLE_RATE,
    master_bus_processor,
    render_composition,
    synth_analog_pad,
    synth_bass,
    synth_drum_hit,
    synth_epiano,
    synth_lead,
    synth_piano,
    synth_pluck_guitar,
    synth_vocal_choir,
    synth_vocal_lead,
)
from exporters import (
    export_abc_notation,
    export_midi,
    export_musicxml,
    export_wav,
)
from band_agents import run_band_rehearsal
from compose_cli import get_builtin_specs


def test_12tet_pitch_and_scales() -> None:
    assert abs(midi_to_freq(69) - 440.0) < 1e-6
    assert abs(midi_to_freq(60) - 261.625565) < 1e-4
    assert note_name_to_midi("C4") == 60
    assert note_name_to_midi("A4") == 69
    assert note_name_to_midi("F#3") == 54
    assert note_name_to_midi("Bb2") == 46
    assert midi_to_note_name(60) == "C4"

    c_maj = get_scale_pitches("C", "major", 60, 72)
    assert c_maj == [60, 62, 64, 65, 67, 69, 71, 72]

    assert scale_degree_to_midi(1, "D", "natural_minor", base_octave=4) == 62  # D4
    assert scale_degree_to_midi(5, "D", "natural_minor", base_octave=4) == 69  # A4
    assert quantize_to_scale(61, "C", "major") in (60, 62)


def test_chord_parsing_and_voice_leading() -> None:
    root_pc, qual, pitches, bass_pc = parse_chord_symbol("Dm9", key_root="D", scale_name="minor")
    assert root_pc == 2
    assert qual == "m9"
    assert len(pitches) >= 4

    r_pc, r_qual, _, _ = parse_chord_symbol("ii9", key_root="F", scale_name="major")
    assert r_pc == 7
    assert "m" in r_qual

    chords = voice_lead_progression(["Dm9", "G13", "Cmaj9", "A7alt"], key_root="C", scale_name="major", num_voices=4)
    assert len(chords) == 4
    for c in chords:
        assert len(c.pitches) == 4
        assert c.pitches == sorted(c.pitches)

    v1 = (48, 55, 64, 72)
    v2_parallel = (50, 57, 65, 74)
    v2_contrary = (50, 53, 62, 69)
    assert voice_transition_cost(v1, v2_parallel) > voice_transition_cost(v1, v2_contrary) + 30.0


def test_dsp_synthesizer_and_vocal_formants() -> None:
    n_samp = int(0.35 * SAMPLE_RATE)
    for fn in (
        synth_epiano,
        synth_piano,
        synth_analog_pad,
        synth_lead,
        synth_pluck_guitar,
        synth_bass,
        synth_vocal_lead,
        synth_vocal_choir,
    ):
        clip = fn(261.63, n_samp, 100, pan=0.0, sr=SAMPLE_RATE)
        assert clip.shape[1] == 2
        assert len(clip) >= n_samp
        assert not np.isnan(clip).any()
        assert not np.isinf(clip).any()
        assert float(np.max(np.abs(clip))) > 0.01

    # Test all 5 vocal vowel formants ('ah', 'eh', 'ee', 'oh', 'oo')
    for vowel in ("ah", "eh", "ee", "oh", "oo"):
        v_clip = synth_vocal_lead(329.63, n_samp, 105, pan=0.0, sr=SAMPLE_RATE, vowel=vowel)
        assert v_clip.shape[1] == 2
        assert float(np.max(np.abs(v_clip))) > 0.02

    kick = synth_drum_hit(36, 120, sr=SAMPLE_RATE)
    mastered = master_bus_processor(kick * 3.0, target_peak_db=-0.8, sr=SAMPLE_RATE)
    peak = float(np.max(np.abs(mastered)))
    expected_peak = 10.0 ** (-0.8 / 20.0)
    assert abs(peak - expected_peak) < 0.02
    assert peak <= 1.0


def test_multi_agent_band_and_conductor_rehearsal() -> None:
    builtins = get_builtin_specs()
    spec = builtins["02_rain_on_4th_lofi_jazz"]
    notes, chords, track_configs, rehearsal = run_band_rehearsal(spec, num_takes=2)

    assert len(notes) > 100
    assert len(chords) >= 8
    assert "initial_plan" in rehearsal
    ip = rehearsal["initial_plan"]
    assert ip["style_assessment"]
    assert ip["song_format"]
    assert ip["section_repetition_plan"]
    assert len(ip["key_chord_progression"]) >= 1
    assert len(ip["song_flow"]) >= 1
    assert len(ip["style_directives"]) >= 1

    assert rehearsal["num_takes"] == 2
    assert len(rehearsal["band_roster"]) >= 4
    assert len(rehearsal["takes"]) == 2

    take1 = rehearsal["takes"][0]
    take2 = rehearsal["takes"][1]

    # Verify agents logged listening to each other
    assert len(take1["listening_logs"]) >= 4
    assert len(take1["conductor_feedback"]) >= 2

    # Verify Take 2 synergy improved after applying Conductor feedback
    assert rehearsal["final_synergy_score"] >= rehearsal["initial_synergy_score"]
    assert take2["overall_synergy_score"] >= take1["overall_synergy_score"]


def test_cross_platform_claude_codex_gemini_formats() -> None:
    # 1. Antigravity / Gemini skill & subagents
    agy_skill = WORKSPACE_ROOT / ".agents" / "skills" / "music-generation" / "SKILL.md"
    assert agy_skill.exists()
    assert "name: music-generation" in agy_skill.read_text(encoding="utf-8")
    assert (WORKSPACE_ROOT / "GEMINI.md").exists()

    # 2. Claude Code skill, command, subagents, and CLAUDE.md
    claude_skill = WORKSPACE_ROOT / ".claude" / "skills" / "music-generation" / "SKILL.md"
    assert claude_skill.exists()
    assert "name: music-generation" in claude_skill.read_text(encoding="utf-8")
    assert (WORKSPACE_ROOT / ".claude" / "commands" / "compose-music.md").exists()
    assert (WORKSPACE_ROOT / "CLAUDE.md").exists()

    expected_agents = [
        "band-keyboardist.md",
        "band-drummer.md",
        "band-bassist.md",
        "band-vocalist.md",
        "band-soloist.md",
        "band-conductor.md",
    ]
    for ag_file in expected_agents:
        c_ag = WORKSPACE_ROOT / ".claude" / "agents" / ag_file
        a_ag = WORKSPACE_ROOT / ".agents" / "agents" / ag_file
        assert c_ag.exists(), f"Missing Claude subagent {c_ag}"
        assert a_ag.exists(), f"Missing Antigravity subagent {a_ag}"

    # 3. OpenAI Codex skill & AGENTS.md
    codex_skill = WORKSPACE_ROOT / ".codex" / "skills" / "music-generation" / "SKILL.md"
    assert codex_skill.exists()
    assert "name: music-generation" in codex_skill.read_text(encoding="utf-8")
    assert (WORKSPACE_ROOT / "AGENTS.md").exists()


def test_exporters_and_rendered_portfolio_examples(tmp_path: Path) -> None:
    from build_examples import get_portfolio_scores

    examples_dir = WORKSPACE_ROOT / "examples"
    assert (examples_dir / "index.html").exists(), "Interactive Studio HTML showcase must exist"

    scores = get_portfolio_scores()
    assert len(scores) == 3
    for spec in scores:
        slug = spec["slug"]
        proj_dir = examples_dir / slug
        assert (proj_dir / f"{slug}.wav").exists()
        assert (proj_dir / f"{slug}.mid").exists()
        assert (proj_dir / f"{slug}.abc").exists()
        assert (proj_dir / f"{slug}.musicxml").exists()
        assert (proj_dir / f"{slug}_analysis.png").exists()
        assert (proj_dir / f"{slug}_rehearsal.json").exists()
        qa_path = proj_dir / f"{slug}_qa_report.json"
        assert qa_path.exists()
        qa = json.loads(qa_path.read_text(encoding="utf-8"))
        assert qa["status"] == "PASS"
        assert 115.0 <= qa["duration_sec"] <= 130.0
        assert not qa["is_clipping"]
        assert not qa["has_nan_or_inf"]
        assert "rehearsal_summary" in qa
        reh = json.loads((proj_dir / f"{slug}_rehearsal.json").read_text(encoding="utf-8"))
        assert "initial_plan" in reh
        assert reh["initial_plan"]["song_format"]
        assert reh["initial_plan"]["section_repetition_plan"]
        assert len(reh["initial_plan"]["style_directives"]) >= 1
