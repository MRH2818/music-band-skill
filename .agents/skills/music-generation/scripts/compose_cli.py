"""
Unified CLI Composer & Score Compiler (`compose_cli.py`).

Compiles declarative JSON score files or built-in multi-section genre presets into:
- Mastered Stereo WAV (`.wav`) and MP3 (`.mp3`)
- Multi-track Standard MIDI File (`.mid`)
- ABC Lead Sheet (`.abc`) and MusicXML Score (`.musicxml`)
- 4-Panel Visual Arrangement & Audio Dashboard (`_analysis.png`)
- QA Metrics Report (`_qa_report.json`)

Usage:
  python .agents/skills/music-generation/scripts/compose_cli.py --preset synthwave --out-dir examples/01_neon_drive
  python .agents/skills/music-generation/scripts/compose_cli.py --spec path/to/score.json --out-dir output/my_track
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from music_engine import (
    ChordEvent,
    NoteEvent,
    generate_arpeggio,
    generate_bassline,
    generate_drum_groove,
    humanize_notes,
    markov_melody,
    note_name_to_midi,
    scale_degree_to_midi,
    voice_lead_progression,
    DRUM_KICK,
    DRUM_SNARE,
    DRUM_RIM,
    DRUM_CLAP,
    DRUM_CLOSED_HAT,
    DRUM_OPEN_HAT,
    DRUM_CRASH,
    DRUM_LOW_TOM,
    DRUM_MID_TOM,
)
from dsp_synth import render_composition, SAMPLE_RATE
from exporters import (
    export_abc_notation,
    export_midi,
    export_mp3,
    export_musicxml,
    export_wav,
)
from analyzer import analyze_composition
from band_agents import run_band_rehearsal


# ---------------------------------------------------------------------------
# Declarative JSON Score Compiler
# ---------------------------------------------------------------------------

def compile_score_spec(spec: Dict[str, Any]) -> Tuple[List[NoteEvent], List[ChordEvent], Dict[str, Dict]]:
    """
    Compile a declarative JSON score specification into NoteEvents, ChordEvents, and track configs.

    Supports both:
    - Explicit note lists (`{"pitch": "C4" or 60, "start": 0.0, "duration": 1.0, "velocity": 100}`)
    - Section-based generators (`chords`, `arp`, `bass`, `melody`, `drums`, `motif`)
    """
    key_root = spec.get("key", "C")
    scale_name = spec.get("scale", "minor")
    seed = int(spec.get("seed", 42))
    swing = float(spec.get("swing", 0.0))
    track_configs: Dict[str, Dict] = spec.get("tracks", {})

    all_notes: List[NoteEvent] = []
    all_chords: List[ChordEvent] = []

    current_beat_offset = 0.0
    sections = spec.get("sections", [])

    for sec_idx, sec in enumerate(sections):
        sec_chords_syms = sec.get("chords", ["i", "VI", "III", "VII"])
        beats_per_chord = sec.get("beats_per_chord", 4.0)
        voicing_low = int(sec.get("voicing_low", 48))
        voicing_high = int(sec.get("voicing_high", 76))

        sec_chords = voice_lead_progression(
            sec_chords_syms,
            key_root=key_root,
            scale_name=scale_name,
            num_voices=int(sec.get("num_voices", 4)),
            beats_per_chord=beats_per_chord,
            low_midi=voicing_low,
            high_midi=voicing_high,
        )
        sec_dur = sum(c.duration_beats for c in sec_chords)

        # Shift chords to section start
        shifted_chords: List[ChordEvent] = []
        for c in sec_chords:
            sc = ChordEvent(
                symbol=c.symbol,
                root_pc=c.root_pc,
                quality=c.quality,
                pitches=c.pitches,
                start_beat=c.start_beat + current_beat_offset,
                duration_beats=c.duration_beats,
                bass_pc=c.bass_pc,
            )
            shifted_chords.append(sc)
            all_chords.append(sc)

        layers = sec.get("layers", {})

        # 1. Chord Pad / Keys layer
        if "chords_track" in layers:
            ct_cfg = layers["chords_track"]
            t_name = ct_cfg.get("track", "chords")
            rhythm = ct_cfg.get("rhythm", "sustained")
            vel = int(ct_cfg.get("velocity", 84))

            for sc in shifted_chords:
                if rhythm == "sustained":
                    for p in sc.pitches:
                        all_notes.append(NoteEvent(p, sc.start_beat, sc.duration_beats * 0.96, vel, track=t_name))
                elif rhythm == "stabs_8th":
                    for s in range(int(round(sc.duration_beats / 0.5))):
                        b = sc.start_beat + s * 0.5
                        v = vel + (10 if s % 2 == 0 else -8)
                        for p in sc.pitches:
                            all_notes.append(NoteEvent(p, b, 0.35, v, track=t_name))
                elif rhythm == "lofi_comp":
                    # Laid-back rhodes chord comping
                    hits = [(0.0, 1.75, vel), (2.0, 1.25, vel - 8), (3.5, 0.45, vel - 12)]
                    for h_off, h_dur, h_vel in hits:
                        if h_off < sc.duration_beats:
                            for idx_p, p in enumerate(sc.pitches):
                                # Slight harp-like roll on chord attack (0.015 beats per voice)
                                roll = idx_p * 0.018
                                all_notes.append(NoteEvent(p, sc.start_beat + h_off + roll, h_dur, h_vel, track=t_name))

        # 2. Arpeggiator layer
        if "arp" in layers:
            arp_cfg = layers["arp"]
            arp_notes = generate_arpeggio(
                shifted_chords,
                pattern=arp_cfg.get("pattern", "up_down"),
                step_beats=float(arp_cfg.get("step_beats", 0.25)),
                octave_span=int(arp_cfg.get("octave_span", 2)),
                gate=float(arp_cfg.get("gate", 0.80)),
                track_name=arp_cfg.get("track", "arp"),
                base_velocity=int(arp_cfg.get("velocity", 86)),
            )
            all_notes.extend(arp_notes)

        # 3. Bassline layer
        if "bass" in layers:
            bass_cfg = layers["bass"]
            bass_notes = generate_bassline(
                shifted_chords,
                key_root=key_root,
                scale_name=scale_name,
                style=bass_cfg.get("style", "driving_16th"),
                octave=int(bass_cfg.get("octave", 2)),
                track_name=bass_cfg.get("track", "bass"),
                seed=seed + sec_idx * 13,
            )
            all_notes.extend(bass_notes)

        # 4. Melody / Motif layer
        if "melody" in layers:
            mel_cfg = layers["melody"]
            if "notes" in mel_cfg:
                # Explicit motif notes relative to section start
                t_name = mel_cfg.get("track", "lead")
                for n_item in mel_cfg["notes"]:
                    raw_p = n_item["pitch"]
                    midi_p = note_name_to_midi(raw_p) if isinstance(raw_p, str) else int(raw_p)
                    all_notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=current_beat_offset + float(n_item["start"]),
                            duration_beats=float(n_item["duration"]),
                            velocity=int(n_item.get("velocity", 98)),
                            track=t_name,
                        )
                    )
            elif "degrees" in mel_cfg:
                # Phrase written in scale degrees: [[degree, start_offset, duration, velocity], ...]
                t_name = mel_cfg.get("track", "lead")
                base_oct = int(mel_cfg.get("octave", 5))
                for deg_item in mel_cfg["degrees"]:
                    deg, st, dur = int(deg_item[0]), float(deg_item[1]), float(deg_item[2])
                    vel = int(deg_item[3]) if len(deg_item) > 3 else 98
                    midi_p = scale_degree_to_midi(deg, key_root, scale_name, base_octave=base_oct)
                    all_notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=current_beat_offset + st,
                            duration_beats=dur,
                            velocity=vel,
                            track=t_name,
                        )
                    )
            else:
                # Seeded procedural melody
                gen_notes = markov_melody(
                    sec_chords,
                    key_root=key_root,
                    scale_name=scale_name,
                    rhythm_pulses=int(mel_cfg.get("pulses", 9)),
                    rhythm_steps=int(mel_cfg.get("steps", 16)),
                    step_beats=float(mel_cfg.get("step_beats", 0.5)),
                    base_octave=int(mel_cfg.get("octave", 5)),
                    style=mel_cfg.get("style", "lyrical"),
                    track_name=mel_cfg.get("track", "lead"),
                    seed=seed + sec_idx * 29,
                )
                for gn in gen_notes:
                    gn.start_beat += current_beat_offset
                    all_notes.append(gn)

        # 5. Counter-melody / Second melodic layer
        if "counter_melody" in layers:
            cm_cfg = layers["counter_melody"]
            t_name = cm_cfg.get("track", "counter")
            base_oct = int(cm_cfg.get("octave", 4))
            if "degrees" in cm_cfg:
                for deg_item in cm_cfg["degrees"]:
                    deg, st, dur = int(deg_item[0]), float(deg_item[1]), float(deg_item[2])
                    vel = int(deg_item[3]) if len(deg_item) > 3 else 86
                    midi_p = scale_degree_to_midi(deg, key_root, scale_name, base_octave=base_oct)
                    all_notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=current_beat_offset + st,
                            duration_beats=dur,
                            velocity=vel,
                            track=t_name,
                        )
                    )

        # 6. Drums layer
        if "drums" in layers:
            d_cfg = layers["drums"]
            d_notes = generate_drum_groove(
                total_beats=sec_dur,
                style=d_cfg.get("style", "synthwave"),
                track_name=d_cfg.get("track", "drums"),
                seed=seed + sec_idx * 7,
            )
            # Optional filter for intro/outro (e.g. "kick_only" or "no_kick")
            mode = d_cfg.get("mode", "full")
            for dn in d_notes:
                if mode == "hats_and_rim" and dn.pitch == DRUM_KICK:
                    continue
                if mode == "kick_and_hats" and dn.pitch in (DRUM_SNARE, DRUM_CLAP):
                    continue
                dn.start_beat += current_beat_offset
                all_notes.append(dn)

        current_beat_offset += sec_dur

    # Explicit top-level custom notes
    for n_item in spec.get("custom_notes", []):
        raw_p = n_item["pitch"]
        midi_p = note_name_to_midi(raw_p) if isinstance(raw_p, str) else int(raw_p)
        all_notes.append(
            NoteEvent(
                pitch=midi_p,
                start_beat=float(n_item["start"]),
                duration_beats=float(n_item["duration"]),
                velocity=int(n_item.get("velocity", 95)),
                track=n_item.get("track", "lead"),
                channel=int(n_item.get("channel", 0)),
            )
        )

    if swing > 0.0 or float(spec.get("humanize_timing", 0.0)) > 0.0:
        all_notes = humanize_notes(
            all_notes,
            swing_amount=swing,
            timing_jitter_beats=float(spec.get("humanize_timing", 0.005)),
            velocity_jitter=int(spec.get("humanize_velocity", 4)),
            seed=seed,
        )

    all_notes.sort(key=lambda x: (x.start_beat, x.track, x.pitch))
    return all_notes, all_chords, track_configs


# ---------------------------------------------------------------------------
# Built-In Multi-Section Portfolio Example Specs
# ---------------------------------------------------------------------------

def get_builtin_specs() -> Dict[str, Dict[str, Any]]:
    """
    Return 5 complete, multi-section musical compositions with composed hooks,
    chord progressions, counter-melodies, basslines, and drum arrangements.
    """
    return {
        "01_neon_horizon_synthwave": {
            "title": "Neon Horizon",
            "genre": "Synthwave / Outrun",
            "key": "D",
            "scale": "natural_minor",
            "bpm": 116,
            "swing": 0.0,
            "humanize_timing": 0.003,
            "seed": 1984,
            "tracks": {
                "pad": {"instrument": "analog_pad", "gain": 0.72, "pan": 0.0, "chorus": 0.35, "reverb": 0.35, "sidechain": 0.55},
                "arp": {"instrument": "polysynth", "gain": 0.65, "pan": -0.20, "delay": 0.25, "reverb": 0.22, "sidechain": 0.40},
                "bass": {"instrument": "synth_bass", "gain": 0.88, "pan": 0.0, "reverb": 0.05, "sidechain": 0.60},
                "lead": {"instrument": "lead_synth", "gain": 0.82, "pan": 0.12, "chorus": 0.25, "delay": 0.30, "reverb": 0.28},
                "bell": {"instrument": "bell", "gain": 0.55, "pan": 0.28, "delay": 0.28, "reverb": 0.38},
                "drums": {"instrument": "drums", "gain": 0.95, "pan": 0.0, "reverb": 0.14},
            },
            "sections": [
                {
                    "name": "Intro - Midnight Highway",
                    "chords": ["Dm9", "Bbmaj7", "Gm7", "Asus4", "A7"],
                    "beats_per_chord": [4.0, 4.0, 4.0, 2.0, 2.0],
                    "layers": {
                        "chords_track": {"track": "pad", "rhythm": "sustained", "velocity": 82},
                        "arp": {"track": "arp", "pattern": "up_down", "step_beats": 0.25, "octave_span": 2, "velocity": 82},
                        "bass": {"track": "bass", "style": "sub_drone", "octave": 2},
                        "drums": {"track": "drums", "style": "synthwave", "mode": "kick_and_hats"},
                    },
                },
                {
                    "name": "Verse - Pulse Drive",
                    "chords": ["Dm9", "Bbmaj7", "Fmaj7", "Cadd9", "Dm9", "Gm7", "Bbmaj7", "A7"],
                    "beats_per_chord": 4.0,
                    "layers": {
                        "chords_track": {"track": "pad", "rhythm": "sustained", "velocity": 86},
                        "arp": {"track": "arp", "pattern": "up", "step_beats": 0.25, "octave_span": 2, "velocity": 86},
                        "bass": {"track": "bass", "style": "driving_16th", "octave": 2},
                        "drums": {"track": "drums", "style": "synthwave", "mode": "full"},
                        "melody": {
                            "track": "lead",
                            "octave": 5,
                            "degrees": [
                                # Bar 1-2 (Dm9 -> Bbmaj7): Catchy nostalgic synth hook
                                [5, 0.0, 1.5, 102], [4, 1.5, 0.5, 94], [3, 2.0, 1.0, 98], [1, 3.0, 1.0, 92],
                                [6, 4.0, 1.5, 106], [5, 5.5, 0.5, 96], [3, 6.0, 2.0, 100],
                                # Bar 3-4 (Fmaj7 -> Cadd9)
                                [3, 8.0, 1.5, 102], [5, 9.5, 0.5, 98], [7, 10.0, 1.0, 106], [8, 11.0, 1.0, 108],
                                [7, 12.0, 1.5, 104], [5, 13.5, 0.5, 96], [4, 14.0, 2.0, 98],
                                # Bar 5-6 (Dm9 -> Gm7)
                                [5, 16.0, 1.5, 105], [8, 17.5, 0.5, 110], [7, 18.0, 1.0, 104], [5, 19.0, 1.0, 98],
                                [4, 20.0, 1.5, 102], [6, 21.5, 0.5, 100], [5, 22.0, 2.0, 98],
                                # Bar 7-8 (Bbmaj7 -> A7)
                                [6, 24.0, 1.0, 104], [5, 25.0, 1.0, 100], [4, 26.0, 1.0, 98], [3, 27.0, 1.0, 96],
                                [2, 28.0, 1.5, 104], [3, 29.5, 0.5, 106], [5, 30.0, 2.0, 112],
                            ],
                        },
                    },
                },
                {
                    "name": "Chorus - Skyline Anthem",
                    "chords": ["Bbmaj7", "Cadd9", "Dm9", "Fmaj7", "Bbmaj7", "Cadd9", "Asus4", "A7", "Dm9"],
                    "beats_per_chord": [4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 2.0, 2.0, 4.0],
                    "layers": {
                        "chords_track": {"track": "pad", "rhythm": "sustained", "velocity": 94},
                        "arp": {"track": "arp", "pattern": "pinky_thumb", "step_beats": 0.25, "octave_span": 2, "velocity": 90},
                        "bass": {"track": "bass", "style": "driving_16th", "octave": 2},
                        "drums": {"track": "drums", "style": "synthwave", "mode": "full"},
                        "melody": {
                            "track": "lead",
                            "octave": 5,
                            "degrees": [
                                [6, 0.0, 1.5, 112], [8, 1.5, 0.5, 114], [10, 2.0, 2.0, 118],
                                [9, 4.0, 1.5, 112], [7, 5.5, 0.5, 106], [5, 6.0, 2.0, 108],
                                [8, 8.0, 1.5, 114], [7, 9.5, 0.5, 108], [5, 10.0, 1.0, 104], [3, 11.0, 1.0, 100],
                                [5, 12.0, 1.5, 108], [6, 13.5, 0.5, 106], [7, 14.0, 2.0, 110],
                                [6, 16.0, 1.5, 112], [8, 17.5, 0.5, 115], [11, 18.0, 2.0, 120],
                                [10, 20.0, 1.5, 116], [9, 21.5, 0.5, 112], [7, 22.0, 2.0, 110],
                                [8, 24.0, 1.5, 114], [7, 25.5, 0.5, 110], [6, 26.0, 1.0, 108], [5, 27.0, 1.0, 112],
                                [8, 28.0, 3.8, 118],
                            ],
                        },
                        "counter_melody": {
                            "track": "bell",
                            "octave": 6,
                            "degrees": [
                                [1, 2.0, 1.0, 88], [3, 3.0, 1.0, 86],
                                [2, 6.0, 1.0, 88], [5, 7.0, 1.0, 90],
                                [1, 10.0, 1.0, 88], [5, 11.0, 1.0, 92],
                                [3, 18.0, 1.0, 90], [5, 19.0, 1.0, 94],
                                [2, 22.0, 1.0, 88], [4, 23.0, 1.0, 86],
                                [1, 28.0, 3.5, 92],
                            ],
                        },
                    },
                },
            ],
        },

        "02_rain_on_4th_lofi_jazz": {
            "title": "Rain on 4th Street",
            "genre": "Lo-Fi Jazz Hop / Neo-Soul",
            "key": "F",
            "scale": "major",
            "bpm": 84,
            "swing": 0.22,
            "humanize_timing": 0.008,
            "humanize_velocity": 6,
            "seed": 404,
            "tracks": {
                "rhodes": {"instrument": "epiano", "gain": 0.80, "pan": -0.12, "chorus": 0.28, "reverb": 0.26, "sidechain": 0.30},
                "vocals": {"instrument": "vocal_lead", "gain": 0.82, "pan": 0.05, "chorus": 0.22, "delay": 0.22, "reverb": 0.30},
                "guitar": {"instrument": "pluck_guitar", "gain": 0.72, "pan": 0.25, "delay": 0.20, "reverb": 0.28},
                "bass": {"instrument": "upright_bass", "gain": 0.88, "pan": 0.0, "reverb": 0.08, "sidechain": 0.35},
                "drums": {"instrument": "drums", "gain": 0.86, "pan": 0.0, "reverb": 0.12},
            },
            "sections": [
                {
                    "name": "Intro - Rhodes & Rain",
                    "chords": ["Gm9", "C13", "Fmaj9", "D7b9"],
                    "beats_per_chord": 4.0,
                    "voicing_low": 48,
                    "voicing_high": 74,
                    "layers": {
                        "chords_track": {"track": "rhodes", "rhythm": "lofi_comp", "velocity": 82},
                        "bass": {"track": "bass", "style": "boom_bap", "octave": 2},
                        "drums": {"track": "drums", "style": "lofi_chillhop", "mode": "hats_and_rim"},
                    },
                },
                {
                    "name": "A Section - Late Night Coffee (Vocal & Guitar Call-Response)",
                    "chords": ["Gm9", "C13", "Fmaj9", "Dm9", "Gm9", "A7alt", "Dm9", "D7b9"],
                    "beats_per_chord": 4.0,
                    "voicing_low": 48,
                    "voicing_high": 74,
                    "layers": {
                        "chords_track": {"track": "rhodes", "rhythm": "lofi_comp", "velocity": 86},
                        "bass": {"track": "bass", "style": "walking_jazz", "octave": 2},
                        "drums": {"track": "drums", "style": "lofi_chillhop", "mode": "full"},
                        "melody": {
                            "track": "vocals",
                            "octave": 5,
                            "degrees": [
                                # Soulful vocal melody with vowel formants over ii9 - V13 - Imaj9 - vi9
                                [2, 0.5, 1.0, 96, "ah"], [4, 1.5, 0.5, 92, "oh"], [6, 2.0, 1.5, 102, "ah"], [5, 3.5, 0.5, 90, "eh"],
                                [5, 4.0, 1.5, 98, "oh"], [3, 5.5, 0.5, 92, "ee"], [2, 6.0, 1.5, 94, "ah"],
                                [1, 8.0, 1.0, 100, "ah"], [3, 9.0, 0.5, 96, "eh"], [5, 9.5, 1.5, 104, "oh"], [6, 11.0, 1.0, 98, "ah"],
                                [5, 12.0, 2.0, 100, "oo"], [3, 14.5, 1.0, 90, "ah"],
                                [2, 16.0, 1.0, 96, "ah"], [4, 17.0, 1.0, 98, "oh"], [6, 18.0, 1.0, 102, "ee"], [8, 19.0, 1.0, 106, "ah"],
                                [7, 20.0, 1.5, 104, "oh"], [6, 21.5, 0.5, 96, "eh"], [5, 22.0, 1.5, 98, "ah"],
                                [6, 24.0, 2.0, 104, "ah"], [5, 26.0, 1.0, 96, "oh"], [3, 27.0, 1.0, 92, "eh"],
                                [6, 28.0, 3.0, 100, "oo"],
                            ],
                        },
                        "counter_melody": {
                            "track": "guitar",
                            "octave": 5,
                            "degrees": [
                                [6, 2.0, 1.5, 84], [5, 6.0, 1.5, 82],
                                [7, 10.0, 1.5, 86], [3, 14.0, 1.5, 84],
                                [4, 18.0, 1.5, 84], [5, 22.0, 1.5, 86],
                                [8, 28.0, 3.5, 88],
                            ],
                        },
                    },
                },
            ],
        },

        "03_starlight_overture_cinematic": {
            "title": "Starlight Overture",
            "genre": "Cinematic Orchestral / Piano & Strings",
            "key": "C",
            "scale": "lydian",
            "bpm": 92,
            "swing": 0.0,
            "humanize_timing": 0.006,
            "humanize_velocity": 5,
            "seed": 2001,
            "tracks": {
                "piano": {"instrument": "piano", "gain": 0.85, "pan": -0.08, "reverb": 0.34},
                "strings": {"instrument": "strings", "gain": 0.78, "pan": 0.0, "chorus": 0.30, "reverb": 0.42},
                "harp": {"instrument": "pluck_guitar", "gain": 0.62, "pan": 0.25, "delay": 0.22, "reverb": 0.38},
                "choir": {"instrument": "vocal_choir", "gain": 0.64, "pan": -0.18, "chorus": 0.28, "reverb": 0.44},
                "bass": {"instrument": "sub_bass", "gain": 0.76, "pan": 0.0, "reverb": 0.15},
            },
            "sections": [
                {
                    "name": "Movement I - Awakening",
                    "chords": ["Cmaj9", "Dadd9", "Em7", "Bm7"],
                    "beats_per_chord": 4.0,
                    "voicing_low": 48,
                    "voicing_high": 76,
                    "layers": {
                        "chords_track": {"track": "strings", "rhythm": "sustained", "velocity": 78},
                        "arp": {"track": "harp", "pattern": "up", "step_beats": 0.5, "octave_span": 2, "velocity": 80},
                        "bass": {"track": "bass", "style": "sub_drone", "octave": 2},
                        "melody": {
                            "track": "piano",
                            "octave": 5,
                            "degrees": [
                                [1, 0.0, 1.5, 96], [2, 1.5, 0.5, 90], [3, 2.0, 2.0, 100],
                                [4, 4.0, 1.5, 104], [5, 5.5, 0.5, 98], [2, 6.0, 2.0, 94],
                                [3, 8.0, 1.5, 100], [5, 9.5, 0.5, 102], [7, 10.0, 2.0, 108],
                                [6, 12.0, 2.0, 102], [5, 14.0, 2.0, 96],
                            ],
                        },
                    },
                },
                {
                    "name": "Movement II - Ascent to Orbit",
                    "chords": ["Am9", "Gadd9", "Dadd9", "Cmaj9", "Am9", "Bm7", "Dadd9", "Cmaj9"],
                    "beats_per_chord": 4.0,
                    "voicing_low": 48,
                    "voicing_high": 79,
                    "layers": {
                        "chords_track": {"track": "strings", "rhythm": "sustained", "velocity": 94},
                        "arp": {"track": "harp", "pattern": "up_down", "step_beats": 0.25, "octave_span": 2, "velocity": 84},
                        "bass": {"track": "bass", "style": "sub_drone", "octave": 2},
                        "melody": {
                            "track": "piano",
                            "octave": 5,
                            "degrees": [
                                [6, 0.0, 1.5, 106], [7, 1.5, 0.5, 104], [8, 2.0, 2.0, 112],
                                [7, 4.0, 1.5, 108], [5, 5.5, 0.5, 100], [3, 6.0, 2.0, 102],
                                [4, 8.0, 1.5, 108], [5, 9.5, 0.5, 106], [6, 10.0, 2.0, 110],
                                [5, 12.0, 3.0, 112], [3, 15.0, 1.0, 96],
                                [6, 16.0, 1.5, 108], [8, 17.5, 0.5, 112], [10, 18.0, 2.0, 118],
                                [9, 20.0, 1.5, 114], [7, 21.5, 0.5, 108], [5, 22.0, 2.0, 106],
                                [6, 24.0, 1.5, 110], [7, 25.5, 0.5, 112], [9, 26.0, 2.0, 116],
                                [8, 28.0, 3.8, 118],
                            ],
                        },
                        "counter_melody": {
                            "track": "choir",
                            "octave": 5,
                            "degrees": [
                                [1, 0.0, 2.0, 86], [5, 4.0, 2.0, 88],
                                [4, 8.0, 2.0, 90], [3, 12.0, 2.0, 88],
                                [6, 16.0, 2.0, 92], [5, 20.0, 2.0, 90],
                                [4, 24.0, 2.0, 94], [1, 28.0, 3.8, 96],
                            ],
                        },
                    },
                },
            ],
        },

        "04_emerald_citadel_chiptune_vgm": {
            "title": "Emerald Citadel",
            "genre": "Upbeat Adventure VGM / Synth Pop",
            "key": "E",
            "scale": "natural_minor",
            "bpm": 132,
            "swing": 0.0,
            "humanize_timing": 0.002,
            "seed": 64,
            "tracks": {
                "lead": {"instrument": "lead_synth", "gain": 0.84, "pan": -0.10, "delay": 0.24, "reverb": 0.20},
                "counter": {"instrument": "polysynth", "gain": 0.68, "pan": 0.20, "chorus": 0.25, "reverb": 0.20},
                "arp": {"instrument": "bell", "gain": 0.60, "pan": 0.15, "delay": 0.20, "reverb": 0.22},
                "bass": {"instrument": "synth_bass", "gain": 0.88, "pan": 0.0, "reverb": 0.06, "sidechain": 0.45},
                "drums": {"instrument": "drums", "gain": 0.92, "pan": 0.0, "reverb": 0.10},
            },
            "sections": [
                {
                    "name": "A Theme - Castle Gates",
                    "chords": ["Em7", "Cadd9", "G", "D", "Em7", "Cadd9", "Am7", "B7"],
                    "beats_per_chord": 4.0,
                    "layers": {
                        "arp": {"track": "arp", "pattern": "alberti", "step_beats": 0.25, "octave_span": 2, "velocity": 86},
                        "bass": {"track": "bass", "style": "driving_16th", "octave": 2},
                        "drums": {"track": "drums", "style": "synthwave", "mode": "full"},
                        "melody": {
                            "track": "lead",
                            "octave": 5,
                            "degrees": [
                                [1, 0.0, 0.75, 106], [2, 0.75, 0.25, 98], [3, 1.0, 1.0, 108], [5, 2.0, 1.0, 112], [3, 3.0, 1.0, 102],
                                [6, 4.0, 1.5, 114], [5, 5.5, 0.5, 106], [3, 6.0, 2.0, 104],
                                [3, 8.0, 0.75, 106], [4, 8.75, 0.25, 100], [5, 9.0, 1.0, 110], [8, 10.0, 1.0, 116], [7, 11.0, 1.0, 110],
                                [7, 12.0, 1.5, 112], [5, 13.5, 0.5, 104], [4, 14.0, 2.0, 102],
                                [1, 16.0, 0.75, 108], [2, 16.75, 0.25, 100], [3, 17.0, 1.0, 110], [5, 18.0, 1.0, 114], [8, 19.0, 1.0, 118],
                                [10, 20.0, 1.5, 118], [9, 21.5, 0.5, 112], [8, 22.0, 2.0, 114],
                                [7, 24.0, 1.0, 110], [6, 25.0, 1.0, 108], [5, 26.0, 1.0, 106], [4, 27.0, 1.0, 104],
                                [5, 28.0, 3.5, 116],
                            ],
                        },
                        "counter_melody": {
                            "track": "counter",
                            "octave": 4,
                            "degrees": [
                                [3, 0.0, 2.0, 88], [5, 2.0, 2.0, 90],
                                [4, 4.0, 2.0, 88], [1, 6.0, 2.0, 86],
                                [5, 8.0, 2.0, 90], [3, 10.0, 2.0, 92],
                                [2, 12.0, 4.0, 88],
                                [3, 16.0, 2.0, 90], [5, 18.0, 2.0, 92],
                                [6, 20.0, 2.0, 94], [4, 22.0, 2.0, 90],
                                [4, 24.0, 2.0, 90], [2, 26.0, 2.0, 88],
                                [3, 28.0, 3.5, 96],
                            ],
                        },
                    },
                },
            ],
        },

        "05_baroque_chaconne_g_minor": {
            "title": "Chaconne in G Minor",
            "genre": "Baroque Chamber Counterpoint",
            "key": "G",
            "scale": "harmonic_minor",
            "bpm": 96,
            "swing": 0.0,
            "humanize_timing": 0.005,
            "humanize_velocity": 4,
            "seed": 1685,
            "tracks": {
                "harpsichord": {"instrument": "pluck_guitar", "gain": 0.80, "pan": -0.18, "reverb": 0.28},
                "strings": {"instrument": "strings", "gain": 0.72, "pan": 0.15, "chorus": 0.20, "reverb": 0.34},
                "soprano": {"instrument": "piano", "gain": 0.82, "pan": 0.05, "reverb": 0.30},
                "continuo": {"instrument": "upright_bass", "gain": 0.84, "pan": 0.0, "reverb": 0.16},
            },
            "sections": [
                {
                    "name": "Variation I - Ground Bass & Canon",
                    "chords": ["Gm", "Dm/F", "Eb", "D7", "Gm", "Cm7", "D7", "G"],
                    "beats_per_chord": 4.0,
                    "voicing_low": 46,
                    "voicing_high": 74,
                    "layers": {
                        "chords_track": {"track": "strings", "rhythm": "sustained", "velocity": 80},
                        "arp": {"track": "harpsichord", "pattern": "alberti", "step_beats": 0.25, "octave_span": 2, "velocity": 86},
                        "bass": {"track": "continuo", "style": "baroque_continuo", "octave": 2},
                        "melody": {
                            "track": "soprano",
                            "octave": 5,
                            "degrees": [
                                # Noble Baroque melodic line concluding with a Picardy Third (G Major)
                                [5, 0.0, 1.5, 102], [6, 1.5, 0.5, 96], [5, 2.0, 1.0, 100], [4, 3.0, 1.0, 96],
                                [3, 4.0, 1.5, 100], [4, 5.5, 0.5, 94], [3, 6.0, 1.0, 98], [2, 7.0, 1.0, 94],
                                [1, 8.0, 1.0, 102], [3, 9.0, 1.0, 104], [6, 10.0, 1.5, 108], [5, 11.5, 0.5, 100],
                                [5, 12.0, 2.0, 106], [4, 14.0, 2.0, 98],
                                [5, 16.0, 1.0, 104], [8, 17.0, 1.0, 112], [7, 18.0, 1.0, 108], [6, 19.0, 1.0, 104],
                                [5, 20.0, 1.0, 106], [4, 21.0, 1.0, 102], [3, 22.0, 1.0, 100], [2, 23.0, 1.0, 98],
                                [3, 24.0, 1.0, 104], [2, 25.0, 1.0, 100], [1, 26.0, 1.0, 98], [7, 27.0, 1.0, 106],
                                # Final bar: Picardy third (B natural in G major = MIDI 71)
                            ],
                        },
                    },
                },
            ],
            "custom_notes": [
                {"pitch": "B5", "start": 28.0, "duration": 3.8, "velocity": 112, "track": "soprano"},
                {"pitch": "G4", "start": 28.0, "duration": 3.8, "velocity": 96, "track": "harpsichord"},
            ],
        },
    }


# ---------------------------------------------------------------------------
# Main Execution Pipeline
# ---------------------------------------------------------------------------

def build_track_bundle(
    spec: Dict[str, Any],
    out_dir: str | Path,
    slug: str = "track",
    rehearsal_takes: int = 2,
) -> Dict[str, Any]:
    """
    Run the Multi-Agent Band & Conductor Rehearsal pipeline on `spec`,
    synthesize the final approved master take, export all formats, and run visual/acoustic QA.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    title = spec.get("title", slug.replace("_", " ").title())
    key_root = spec.get("key", "C")
    scale_name = spec.get("scale", "minor")
    bpm = float(spec.get("bpm", 120.0))

    if spec.get("sections"):
        notes, chords, track_configs, rehearsal_report = run_band_rehearsal(spec, num_takes=rehearsal_takes)
    else:
        notes, chords, track_configs = compile_score_spec(spec)
        rehearsal_report = {
            "band_roster": [],
            "conductor": "ConductorAgent",
            "num_takes": 1,
            "initial_synergy_score": 90.0,
            "final_synergy_score": 90.0,
            "synergy_improvement": 0.0,
            "takes": [],
        }

    total_beats = max((n.end_beat for n in notes), default=16.0)

    stereo_audio, _ = render_composition(
        notes=notes,
        track_configs=track_configs,
        bpm=bpm,
        total_beats=total_beats,
        tail_seconds=2.2,
        sr=SAMPLE_RATE,
    )

    wav_file = export_wav(stereo_audio, out_path / f"{slug}.wav", sr=SAMPLE_RATE)
    mp3_file = export_mp3(wav_file, out_path / f"{slug}.mp3")
    mid_file = export_midi(notes, out_path / f"{slug}.mid", bpm=bpm, track_configs=track_configs)
    abc_file = export_abc_notation(notes, chords, out_path / f"{slug}.abc", title=title, key_root=key_root, scale_name=scale_name, bpm=bpm)
    xml_file = export_musicxml(notes, out_path / f"{slug}.musicxml", title=title, bpm=bpm)

    spec_file = out_path / f"{slug}_score.json"
    spec_file.write_text(json.dumps(spec, indent=2), encoding="utf-8")

    rehearsal_file = out_path / f"{slug}_rehearsal.json"
    rehearsal_file.write_text(json.dumps(rehearsal_report, indent=2), encoding="utf-8")

    png_file = out_path / f"{slug}_analysis.png"
    qa_file = out_path / f"{slug}_qa_report.json"
    report = analyze_composition(
        stereo_audio=stereo_audio,
        notes=notes,
        chords=chords,
        output_png=png_file,
        output_json=qa_file,
        title=title,
        bpm=bpm,
        key_root=key_root,
        scale_name=scale_name,
        sr=SAMPLE_RATE,
    )

    report["rehearsal_summary"] = {
        "num_takes": rehearsal_report["num_takes"],
        "initial_synergy_score": rehearsal_report["initial_synergy_score"],
        "final_synergy_score": rehearsal_report["final_synergy_score"],
        "synergy_improvement": rehearsal_report["synergy_improvement"],
        "band_roster": rehearsal_report["band_roster"],
    }
    report["files"] = {
        "wav": str(wav_file),
        "mp3": str(mp3_file) if mp3_file else None,
        "midi": str(mid_file),
        "abc": str(abc_file),
        "musicxml": str(xml_file),
        "score_json": str(spec_file),
        "rehearsal_json": str(rehearsal_file),
        "analysis_png": str(png_file),
        "qa_json": str(qa_file),
    }
    qa_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Music Generation Skill CLI Composer")
    parser.add_argument("--spec", type=str, help="Path to JSON score specification file")
    parser.add_argument("--preset", type=str, help="Name of built-in preset (or 'all' to build all 5 showcase examples)")
    parser.add_argument("--out-dir", type=str, default="examples", help="Output directory")
    parser.add_argument("--slug", type=str, default=None, help="Base filename slug")
    args = parser.parse_args()

    builtins = get_builtin_specs()

    if args.spec:
        spec_p = Path(args.spec)
        spec_data = json.loads(spec_p.read_text(encoding="utf-8"))
        slug = args.slug or spec_p.stem
        rep = build_track_bundle(spec_data, args.out_dir, slug=slug)
        print(json.dumps(rep, indent=2))
    elif args.preset == "all" or (not args.spec and not args.preset):
        base_out = Path(args.out_dir)
        summaries = []
        for preset_key, spec_data in builtins.items():
            print(f"Rendering '{spec_data['title']}' ({preset_key})...")
            rep = build_track_bundle(spec_data, base_out / preset_key, slug=preset_key)
            summaries.append(rep)
        manifest_path = base_out / "manifest.json"
        manifest_path.write_text(json.dumps(summaries, indent=2), encoding="utf-8")
        print(f"Successfully rendered {len(summaries)} complete example bundles to {base_out.resolve()}")
    else:
        key = args.preset
        matched = None
        for k, v in builtins.items():
            if key == k or key in k:
                matched = (k, v)
                break
        if not matched:
            raise SystemExit(f"Unknown preset '{key}'. Available: {list(builtins.keys())}")
        slug = args.slug or matched[0]
        rep = build_track_bundle(matched[1], args.out_dir, slug=slug)
        print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
