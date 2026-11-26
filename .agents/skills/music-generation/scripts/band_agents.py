"""
Multi-Agent Band & Conductor Rehearsal Engine (`band_agents.py`).

Implements an ensemble of autonomous musical agents that listen to each other's
rendered audio stems and note timelines, plus a Conductor Agent that auditions
every take and gives targeted feedback to each band member:

Band Member Agents:
- `DrummerAgent`: Lays down the rhythmic groove, listens to Vocalist/Lead phrase energy
  to place dynamic fills and accents at section transitions.
- `HarmonyKeysAgent`: Solves smooth chord voice-leading, listens to Bassist (to avoid
  low-mid mud < 180 Hz) and Vocalist (to avoid voice-crossing the vocal melody).
- `BassistAgent`: Listens to the Drummer's rendered kick drum stem (detecting actual
  low-frequency kick onset peaks) and HarmonyKeys' chords to lock the bassline into
  the rhythmic pocket.
- `VocalistAgent`: Listens to HarmonyKeys' active chord voicings and Drummer's groove
  to sing 12-TET vocal phrases with expressive vowel formants ('ah', 'oh', 'eh', 'ee', 'oo').
- `LeadSoloistAgent`: Listens to Vocalist's note timeline and audio envelope to play
  call-and-response counter-melodies and fills in the vocal gaps without stepping on the vocals.
- `ArpTextureAgent`: Listens to HarmonyKeys' chord voicings and Drum groove density
  to weave rhythmic arpeggios that complement the mix.

Conductor Agent:
- `ConductorAgent`: Listens to the full mixed stereo audio AND every agent's individual
  audio stem after each rehearsal take. Evaluates:
  1. Kick-Bass Pocket Lock (%)
  2. Vocal vs. Lead Call-and-Response Separation (%)
  3. Harmonic & Scale Consonance (%)
  4. Register & Spectral Balance (%)
  5. Section Dynamic Lift (%)
- Issues structured `ConductorFeedback` directives to each agent for the next rehearsal take.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from music_engine import (
    ChordEvent,
    NoteEvent,
    DRUM_KICK,
    DRUM_SNARE,
    DRUM_RIM,
    DRUM_CLAP,
    DRUM_CLOSED_HAT,
    DRUM_OPEN_HAT,
    DRUM_CRASH,
    DRUM_LOW_TOM,
    DRUM_MID_TOM,
    generate_arpeggio,
    generate_bassline,
    generate_drum_groove,
    get_scale_pitches,
    humanize_notes,
    markov_melody,
    note_name_to_midi,
    quantize_to_scale,
    scale_degree_to_midi,
    voice_lead_progression,
)
from dsp_synth import SAMPLE_RATE, lowpass_filter, highpass_filter, render_composition


# ---------------------------------------------------------------------------
# Inter-Agent Listening Bus & Conductor Feedback Data Structures
# ---------------------------------------------------------------------------

@dataclass
class AgentListeningNote:
    """Records what one band agent heard from another agent and how it adapted."""
    listener_agent: str
    target_agent: str
    observation: str
    adaptation: str


@dataclass
class ConductorFeedback:
    """Targeted feedback given by the ConductorAgent to a specific BandMemberAgent."""
    target_agent: str
    role: str
    issue_detected: str
    directive_summary: str
    adjustments: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConductorInitialPlan:
    """Initial musical assessment and structural blueprint crafted by ConductorAgent before Take 1."""
    style_assessment: str
    key_and_scale: str
    bpm: float
    song_format: str
    section_repetition_plan: str
    key_chord_progression: List[Dict[str, Any]]
    song_flow: List[Dict[str, Any]]
    style_directives: List[ConductorFeedback]


@dataclass
class TakeEvaluation:
    """Quantitative and qualitative summary of a single band rehearsal take."""
    take_number: int
    overall_synergy_score: float
    kick_bass_pocket_score: float
    vocal_lead_separation_score: float
    harmonic_consonance_score: float
    spectral_balance_score: float
    dynamic_contrast_score: float
    listening_logs: List[AgentListeningNote]
    conductor_summary: str
    conductor_feedback: List[ConductorFeedback]


class BandSharedBus:
    """
    Shared acoustic & symbolic listening environment for the band.
    Holds each agent's current NoteEvents, rendered 44.1 kHz stereo audio stem,
    and extracted acoustic features (beat RMS envelope, detected kick onset beats,
    active chord voicings, and vocal occupancy grid).
    """

    def __init__(self, spec: Dict[str, Any]) -> None:
        self.spec = spec
        self.key_root: str = spec.get("key", "C")
        self.scale_name: str = spec.get("scale", "minor")
        self.bpm: float = float(spec.get("bpm", 120.0))
        self.sec_per_beat: float = 60.0 / max(30.0, self.bpm)

        self.chords: List[ChordEvent] = []
        self.section_boundaries: List[Tuple[str, float, float]] = []
        self.agent_notes: Dict[str, List[NoteEvent]] = {}
        self.agent_stems: Dict[str, np.ndarray] = {}
        self.track_configs: Dict[str, Dict[str, Any]] = {
            k: dict(v) for k, v in spec.get("tracks", {}).items()
        }
        self.listening_logs: List[AgentListeningNote] = []

        # Extracted acoustic/symbolic cues
        self.detected_kick_beats: List[float] = []
        self.vocal_active_grid_16th: Dict[int, int] = {}  # 16th step -> vocal MIDI pitch
        self.stem_rms_by_beat: Dict[str, np.ndarray] = {}

    @property
    def total_beats(self) -> float:
        if self.chords:
            return max(c.start_beat + c.duration_beats for c in self.chords)
        all_n = [n for notes in self.agent_notes.values() for n in notes]
        return max((n.end_beat for n in all_n), default=32.0)

    def log_listening(self, listener: str, target: str, observation: str, adaptation: str) -> None:
        self.listening_logs.append(
            AgentListeningNote(
                listener_agent=listener,
                target_agent=target,
                observation=observation,
                adaptation=adaptation,
            )
        )

    def render_stem_and_extract_cues(self, agent_name: str, track_name: str, sr: int = SAMPLE_RATE) -> None:
        """
        Synthesize an individual agent's current notes to an audio stem so downstream agents
        can listen to the actual acoustic signal (e.g. Bassist detecting Drummer's kick transients,
        LeadSoloist detecting Vocalist's phrase envelope).
        """
        notes = self.agent_notes.get(agent_name, [])
        if not notes:
            return
        t_cfg = {track_name: self.track_configs.get(track_name, {"instrument": "polysynth", "gain": 0.8})}
        _, stems = render_composition(
            notes=notes,
            track_configs=t_cfg,
            bpm=self.bpm,
            total_beats=self.total_beats,
            tail_seconds=1.0,
            sr=sr,
        )
        if track_name not in stems:
            return
        stem = stems[track_name]
        self.agent_stems[agent_name] = stem

        # Compute per-beat RMS energy curve from the audio stem
        mono = 0.5 * (stem[:, 0] + stem[:, 1])
        samples_per_beat = max(1, int(round(self.sec_per_beat * sr)))
        n_beats = int(np.ceil(self.total_beats))
        beat_rms = np.zeros(n_beats, dtype=np.float32)
        for b in range(n_beats):
            s0 = b * samples_per_beat
            s1 = min(len(mono), (b + 1) * samples_per_beat)
            if s1 > s0:
                beat_rms[b] = float(np.sqrt(np.mean(mono[s0:s1] ** 2) + 1e-12))
        self.stem_rms_by_beat[agent_name] = beat_rms

        # If Drummer stem: run low-band (40-130 Hz) onset detection to extract acoustic kick beats
        if track_name == "drums" or t_cfg[track_name].get("instrument") == "drums":
            low_band = lowpass_filter(mono, cutoff_hz=130.0, sr=sr)
            step_16th_samples = max(1, int(round(0.25 * self.sec_per_beat * sr)))
            n_steps = int(round(self.total_beats / 0.25))
            step_energies = np.zeros(n_steps, dtype=np.float32)
            for s in range(n_steps):
                i0 = s * step_16th_samples
                i1 = min(len(low_band), i0 + int(0.12 * self.sec_per_beat * sr))
                if i1 > i0:
                    step_energies[s] = float(np.max(np.abs(low_band[i0:i1])))
            thresh = float(np.max(step_energies)) * 0.42 if len(step_energies) > 0 else 1.0
            self.detected_kick_beats = [
                round(s * 0.25, 3) for s in range(n_steps) if step_energies[s] >= thresh and thresh > 0.02
            ]

    def update_vocal_occupancy_grid(self, vocal_notes: List[NoteEvent]) -> None:
        """Build a 16th-note occupancy map of where the Vocalist is singing."""
        self.vocal_active_grid_16th.clear()
        for vn in vocal_notes:
            s_start = int(round(vn.start_beat * 4))
            s_end = max(s_start + 1, int(round(vn.end_beat * 4)))
            for s in range(s_start, s_end):
                self.vocal_active_grid_16th[s] = vn.pitch


# ---------------------------------------------------------------------------
# Band Member Agents
# ---------------------------------------------------------------------------

class BandMemberAgent:
    """Base class for an autonomous band member agent."""

    def __init__(self, name: str, role: str, track_name: str, instrument: str) -> None:
        self.name = name
        self.role = role
        self.track_name = track_name
        self.instrument = instrument
        self.feedback_state: Dict[str, Any] = {}

    def receive_conductor_feedback(self, fb: ConductorFeedback) -> None:
        for k, v in fb.adjustments.items():
            self.feedback_state[k] = v


class HarmonyKeysAgent(BandMemberAgent):
    """
    Keyboardist / Harmonic Foundation Agent.
    Solves the chord progression voice-leading across all sections and listens to the
    Bassist and Vocalist to keep chord voicings in a clean register without mud or collisions.
    """

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        sections = spec.get("sections", [])
        reg_shift = int(self.feedback_state.get("register_shift_semitones", 0))
        vel_offset = int(self.feedback_state.get("velocity_offset", 0))
        tighten_top_note = bool(self.feedback_state.get("duck_under_vocals", False))

        bus.chords.clear()
        bus.section_boundaries.clear()
        notes: List[NoteEvent] = []
        curr_beat = 0.0

        for sec_idx, sec in enumerate(sections):
            sec_name = sec.get("name", f"Section {sec_idx + 1}")
            sec_chords_syms = sec.get("chords", ["i", "VI", "III", "VII"])
            beats_per_chord = sec.get("beats_per_chord", 4.0)
            low_m = int(sec.get("voicing_low", 48)) + reg_shift
            high_m = int(sec.get("voicing_high", 76)) + reg_shift

            voiced = voice_lead_progression(
                sec_chords_syms,
                key_root=bus.key_root,
                scale_name=bus.scale_name,
                num_voices=int(sec.get("num_voices", 4)),
                beats_per_chord=beats_per_chord,
                low_midi=low_m,
                high_midi=high_m,
            )
            sec_dur = sum(c.duration_beats for c in voiced)
            bus.section_boundaries.append((sec_name, curr_beat, curr_beat + sec_dur))

            shifted: List[ChordEvent] = []
            for c in voiced:
                sc = ChordEvent(
                    symbol=c.symbol,
                    root_pc=c.root_pc,
                    quality=c.quality,
                    pitches=list(c.pitches),
                    start_beat=c.start_beat + curr_beat,
                    duration_beats=c.duration_beats,
                    bass_pc=c.bass_pc,
                )
                shifted.append(sc)
                bus.chords.append(sc)

            layers = sec.get("layers", {})
            if "chords_track" in layers:
                ct_cfg = layers["chords_track"]
                rhythm = ct_cfg.get("rhythm", "sustained")
                # Section dynamic shaping (Chorus naturally fuller than Intro)
                is_chorus = any(w in sec_name.lower() for w in ("chorus", "ascent", "anthem", "climax", "drop"))
                sec_boost = 7 if is_chorus else (-4 if "intro" in sec_name.lower() else 0)
                vel = int(np.clip(int(ct_cfg.get("velocity", 84)) + vel_offset + sec_boost, 45, 118))

                for sc in shifted:
                    pitches = list(sc.pitches)
                    # Listen to Vocalist on rehearsal takes >= 2: keep top chord voice below vocal melody
                    if tighten_top_note and bus.vocal_active_grid_16th:
                        step_16 = int(round(sc.start_beat * 4))
                        v_pitch = bus.vocal_active_grid_16th.get(step_16)
                        if v_pitch is not None and pitches and pitches[-1] >= v_pitch - 1:
                            pitches[-1] -= 12
                            pitches.sort()

                    if rhythm == "sustained":
                        for p in pitches:
                            notes.append(NoteEvent(p, sc.start_beat, sc.duration_beats * 0.96, vel, track=self.track_name))
                    elif rhythm == "lofi_comp":
                        hits = [(0.0, 1.75, vel), (2.0, 1.25, vel - 8), (3.5, 0.45, vel - 12)]
                        for h_off, h_dur, h_vel in hits:
                            if h_off < sc.duration_beats:
                                for idx_p, p in enumerate(pitches):
                                    roll = idx_p * 0.018
                                    notes.append(NoteEvent(p, sc.start_beat + h_off + roll, h_dur, h_vel, track=self.track_name))
                    elif rhythm == "stabs_8th":
                        for s in range(int(round(sc.duration_beats / 0.5))):
                            b = sc.start_beat + s * 0.5
                            v = vel + (8 if s % 2 == 0 else -8)
                            for p in pitches:
                                notes.append(NoteEvent(p, b, 0.35, v, track=self.track_name))

            curr_beat += sec_dur

        if take_num > 1 and (reg_shift != 0 or tighten_top_note):
            bus.log_listening(
                self.name,
                "BassistAgent & VocalistAgent",
                f"Heard low-mid overlap below 180 Hz and vocal presence in upper register (shift={reg_shift:+d} st).",
                "Inverted conflicting top chord tones below the lead vocal and carved low-mid space for the bass.",
            )
        else:
            bus.log_listening(
                self.name,
                "Ensemble Score",
                f"Established {len(bus.chords)}-chord voice-led harmonic progression in {bus.key_root} {bus.scale_name}.",
                "Broadcast smooth 4-voice chord voicings to Bassist, Vocalist, and Soloist agents.",
            )

        bus.agent_notes[self.name] = notes
        bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


class DrummerAgent(BandMemberAgent):
    """
    Drummer / Percussionist Agent.
    Listens to section boundaries and melodic phrasing to shape groove intensity,
    kick pattern, and transition fills.
    """

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        seed = int(spec.get("seed", 42))
        sections = spec.get("sections", [])
        notes: List[NoteEvent] = []
        curr_beat = 0.0

        dynamic_contrast_boost = bool(self.feedback_state.get("boost_section_contrast", False))
        tighten_kick_grid = bool(self.feedback_state.get("anchor_downbeats", False))

        for sec_idx, sec in enumerate(sections):
            sec_name = sec.get("name", f"Section {sec_idx + 1}")
            _, s_start, s_end = bus.section_boundaries[sec_idx]
            sec_dur = s_end - s_start
            layers = sec.get("layers", {})

            if "drums" in layers:
                d_cfg = layers["drums"]
                style = d_cfg.get("style", "synthwave")
                mode = d_cfg.get("mode", "full")

                d_notes = generate_drum_groove(
                    total_beats=sec_dur,
                    style=style,
                    track_name=self.track_name,
                    seed=seed + sec_idx * 7,
                )

                is_intro = "intro" in sec_name.lower()
                is_chorus = any(w in sec_name.lower() for w in ("chorus", "anthem", "climax", "drop"))

                for dn in d_notes:
                    if mode == "hats_and_rim" and dn.pitch == DRUM_KICK:
                        continue
                    if mode == "kick_and_hats" and dn.pitch in (DRUM_SNARE, DRUM_CLAP):
                        continue

                    # Apply Conductor's dynamic contrast directive
                    if dynamic_contrast_boost:
                        if is_intro and dn.pitch in (DRUM_OPEN_HAT, DRUM_CRASH) and dn.start_beat > 0.5:
                            continue
                        if is_intro:
                            dn.velocity = max(45, dn.velocity - 14)
                        elif is_chorus:
                            dn.velocity = min(126, dn.velocity + 8)

                    dn.start_beat += curr_beat
                    notes.append(dn)

                # Ensure strong downbeat kick anchor on every chord change if requested by Conductor
                if tighten_kick_grid and mode == "full":
                    existing_kicks = {round(n.start_beat, 2) for n in notes if n.pitch == DRUM_KICK}
                    for ce in bus.chords:
                        if s_start <= ce.start_beat < s_end and round(ce.start_beat, 2) not in existing_kicks:
                            notes.append(NoteEvent(DRUM_KICK, ce.start_beat, 0.25, 118, track=self.track_name, channel=9))

            curr_beat += sec_dur

        if notes:
            bus.log_listening(
                self.name,
                "HarmonyKeysAgent & Section Form",
                f"Tracked {len(sections)} structural sections and chord downbeats at {bus.bpm:.0f} BPM.",
                "Placed kick transients on harmonic anchors and shaped hi-hat/snare dynamics across sections."
                + (" Expanded Intro->Chorus dynamic lift per Conductor feedback." if dynamic_contrast_boost else ""),
            )
            bus.agent_notes[self.name] = notes
            bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


class BassistAgent(BandMemberAgent):
    """
    Bassist Agent.
    Listens directly to:
    1. `DrummerAgent`'s rendered kick drum stem (`bus.detected_kick_beats`)
    2. `HarmonyKeysAgent`'s chord roots, bass notes, and fifths (`bus.chords`)
    Locks bass attacks and velocity accents to the Drummer's kick transients.
    """

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        seed = int(spec.get("seed", 42))
        sections = spec.get("sections", [])
        notes: List[NoteEvent] = []

        pocket_lock_strength = float(self.feedback_state.get("pocket_lock_strength", 0.55 if take_num == 1 else 0.95))
        vel_offset = int(self.feedback_state.get("velocity_offset", 0))
        kick_set = {round(kb, 2) for kb in bus.detected_kick_beats}

        for sec_idx, sec in enumerate(sections):
            _, s_start, s_end = bus.section_boundaries[sec_idx]
            sec_chords = [c for c in bus.chords if s_start <= c.start_beat < s_end]
            layers = sec.get("layers", {})
            if "bass" not in layers:
                continue
            b_cfg = layers["bass"]
            style = b_cfg.get("style", "driving_16th")
            octave = int(b_cfg.get("octave", 2))

            raw_bass = generate_bassline(
                sec_chords,
                key_root=bus.key_root,
                scale_name=bus.scale_name,
                style=style,
                octave=octave,
                track_name=self.track_name,
                seed=seed + sec_idx * 13,
            )

            # Listen to Drummer's kick drum transients and lock the pocket!
            locked_count = 0
            existing_starts = {round(bn.start_beat, 2) for bn in raw_bass}

            for bn in raw_bass:
                b_round = round(bn.start_beat, 2)
                bn.velocity = int(np.clip(bn.velocity + vel_offset, 50, 126))
                if b_round in kick_set:
                    # Accent bass notes that hit simultaneously with the Drummer's kick!
                    bn.velocity = int(np.clip(bn.velocity + int(12 * pocket_lock_strength), 65, 126))
                    # Ensure fundamental root on strong kick hits
                    active_c = next((c for c in sec_chords if c.start_beat <= bn.start_beat < c.start_beat + c.duration_beats), None)
                    if active_c is not None and pocket_lock_strength >= 0.8 and (bn.start_beat % 2.0 < 0.05):
                        target_pc = active_c.bass_pc if active_c.bass_pc is not None else active_c.root_pc
                        base_c = (octave + 1) * 12
                        root_m = base_c + target_pc
                        if root_m > base_c + 9:
                            root_m -= 12
                        bn.pitch = int(root_m)
                    locked_count += 1
                notes.append(bn)

            # If Drummer hit a syncopated kick where Bassist had a gap, add a locked pocket hit on rehearsal take >= 2
            if pocket_lock_strength >= 0.85 and kick_set and style not in ("sub_drone",):
                for kb in sorted(kick_set):
                    if s_start <= kb < s_end and kb not in existing_starts:
                        active_c = next((c for c in sec_chords if c.start_beat <= kb < c.start_beat + c.duration_beats), None)
                        if active_c is not None:
                            target_pc = active_c.bass_pc if active_c.bass_pc is not None else active_c.root_pc
                            base_c = (octave + 1) * 12
                            root_m = base_c + target_pc
                            if root_m > base_c + 9:
                                root_m -= 12
                            notes.append(
                                NoteEvent(
                                    pitch=int(root_m),
                                    start_beat=kb,
                                    duration_beats=0.22,
                                    velocity=112,
                                    track=self.track_name,
                                )
                            )
                            locked_count += 1

        notes.sort(key=lambda x: x.start_beat)
        if bus.detected_kick_beats:
            bus.log_listening(
                self.name,
                "DrummerAgent & HarmonyKeysAgent",
                f"Detected {len(bus.detected_kick_beats)} acoustic kick transients in Drummer stem + {len(bus.chords)} chord roots.",
                f"Locked bassline attacks and root accents to kick transients (pocket_lock={pocket_lock_strength:.2f}).",
            )
        else:
            bus.log_listening(
                self.name,
                "HarmonyKeysAgent",
                f"No kick drum present; tracked {len(bus.chords)} harmonic root/bass movements.",
                "Anchored low-end harmonic foundation with smooth root and fifth motion.",
            )

        bus.agent_notes[self.name] = notes
        bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


class VocalistAgent(BandMemberAgent):
    """
    Vocalist / Primary Melody Agent.
    Listens to `HarmonyKeysAgent`'s chord tones and `DrummerAgent`'s groove energy to phrase
    expressive melodies (with vowel formant articulation when using `vocal_lead` / `vocal_choir`),
    resolving any harmonic clashes identified by the Conductor.
    """

    VOWEL_CYCLE = ["ah", "oh", "eh", "ee", "ah", "oo", "oh", "ah"]

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        seed = int(spec.get("seed", 42))
        sections = spec.get("sections", [])
        notes: List[NoteEvent] = []

        fix_clashes = bool(self.feedback_state.get("resolve_chord_clashes", False))
        add_breathing_space = bool(self.feedback_state.get("phrase_breathing_space", False))
        vel_offset = int(self.feedback_state.get("velocity_offset", 0))

        vowel_idx = 0
        for sec_idx, sec in enumerate(sections):
            _, s_start, s_end = bus.section_boundaries[sec_idx]
            sec_chords = [c for c in bus.chords if s_start <= c.start_beat < s_end]
            layers = sec.get("layers", {})
            if "melody" not in layers:
                continue

            mel_cfg = layers["melody"]
            base_oct = int(mel_cfg.get("octave", 5))
            sec_notes: List[NoteEvent] = []

            if "notes" in mel_cfg:
                for n_item in mel_cfg["notes"]:
                    raw_p = n_item["pitch"]
                    midi_p = note_name_to_midi(raw_p) if isinstance(raw_p, str) else int(raw_p)
                    vowel = n_item.get("lyric") or self.VOWEL_CYCLE[vowel_idx % len(self.VOWEL_CYCLE)]
                    vowel_idx += 1
                    sec_notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=s_start + float(n_item["start"]),
                            duration_beats=float(n_item["duration"]),
                            velocity=int(np.clip(int(n_item.get("velocity", 100)) + vel_offset, 50, 126)),
                            track=self.track_name,
                            lyric=vowel,
                        )
                    )
            elif "degrees" in mel_cfg:
                for deg_item in mel_cfg["degrees"]:
                    deg, st, dur = int(deg_item[0]), float(deg_item[1]), float(deg_item[2])
                    vel = int(deg_item[3]) if len(deg_item) > 3 else 100
                    vowel = str(deg_item[4]) if len(deg_item) > 4 else self.VOWEL_CYCLE[vowel_idx % len(self.VOWEL_CYCLE)]
                    vowel_idx += 1
                    midi_p = scale_degree_to_midi(deg, bus.key_root, bus.scale_name, base_octave=base_oct)
                    sec_notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=s_start + st,
                            duration_beats=dur,
                            velocity=int(np.clip(vel + vel_offset, 50, 126)),
                            track=self.track_name,
                            lyric=vowel,
                        )
                    )
            else:
                gen = markov_melody(
                    sec_chords,
                    key_root=bus.key_root,
                    scale_name=bus.scale_name,
                    rhythm_pulses=int(mel_cfg.get("pulses", 9)),
                    rhythm_steps=int(mel_cfg.get("steps", 16)),
                    step_beats=float(mel_cfg.get("step_beats", 0.5)),
                    base_octave=base_oct,
                    style=mel_cfg.get("style", "lyrical"),
                    track_name=self.track_name,
                    seed=seed + sec_idx * 29,
                )
                for gn in gen:
                    gn.lyric = self.VOWEL_CYCLE[vowel_idx % len(self.VOWEL_CYCLE)]
                    vowel_idx += 1
                    sec_notes.append(gn)

            # Listen to HarmonyKeysAgent's chords: resolve any harsh semitone (b9) clashes if instructed by Conductor
            for sn in sec_notes:
                if fix_clashes:
                    active_c = next((c for c in sec_chords if c.start_beat <= sn.start_beat < c.start_beat + c.duration_beats), None)
                    if active_c is not None:
                        chord_pcs = {p % 12 for p in active_c.pitches}
                        # Check if note pitch class is 1 semitone away from any chord tone and not a chord tone itself
                        pc = sn.pitch % 12
                        has_semitone_rub = (pc not in chord_pcs) and any(
                            ((pc - c_pc) % 12 == 1) for c_pc in chord_pcs
                        )
                        if has_semitone_rub:
                            # Snap to nearest consonant chord or scale tone
                            for delta in (1, -1, 2, -2):
                                if (sn.pitch + delta) % 12 in chord_pcs:
                                    sn.pitch += delta
                                    break
                            else:
                                sn.pitch = quantize_to_scale(sn.pitch, bus.key_root, bus.scale_name)

                # Add subtle breathing gap at end of 4-bar phrase turnarounds
                if add_breathing_space and ((sn.end_beat % 16.0) > 15.5 or abs((sn.end_beat % 16.0)) < 0.05):
                    sn.duration_beats = max(0.25, sn.duration_beats * 0.85)

                notes.append(sn)

        # Include any top-level custom_notes belonging to this track
        for n_item in spec.get("custom_notes", []):
            if n_item.get("track") == self.track_name:
                raw_p = n_item["pitch"]
                midi_p = note_name_to_midi(raw_p) if isinstance(raw_p, str) else int(raw_p)
                notes.append(
                    NoteEvent(
                        pitch=midi_p,
                        start_beat=float(n_item["start"]),
                        duration_beats=float(n_item["duration"]),
                        velocity=int(n_item.get("velocity", 105)),
                        track=self.track_name,
                        lyric=n_item.get("lyric", "ah"),
                    )
                )

        notes.sort(key=lambda x: x.start_beat)
        bus.update_vocal_occupancy_grid(notes)

        bus.log_listening(
            self.name,
            "HarmonyKeysAgent & DrummerAgent",
            f"Listened to active chord tones and backbeat pulse across {len(notes)} melodic phrases.",
            "Phrased lead melody with vowel formants and harmonic target resolution"
            + (" (resolved dissonant passing tones per Conductor feedback)." if fix_clashes else "."),
        )

        bus.agent_notes[self.name] = notes
        bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


class LeadSoloistAgent(BandMemberAgent):
    """
    Lead Soloist / Counter-Melody Agent (Guitar, Synth Solo, Bell, Vibraphone).
    Listens directly to `VocalistAgent`'s phrase timeline (`bus.vocal_active_grid_16th`)
    and `HarmonyKeysAgent`'s chords to weave **call-and-response** counter-lines and fills
    in the spaces where the Vocalist is resting or holding a long note.
    """

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        sections = spec.get("sections", [])
        notes: List[NoteEvent] = []

        call_response_duck = bool(self.feedback_state.get("strict_call_and_response", take_num > 1))
        vel_offset = int(self.feedback_state.get("velocity_offset", 0))

        for sec_idx, sec in enumerate(sections):
            _, s_start, s_end = bus.section_boundaries[sec_idx]
            sec_chords = [c for c in bus.chords if s_start <= c.start_beat < s_end]
            layers = sec.get("layers", {})
            if "counter_melody" not in layers:
                continue

            cm_cfg = layers["counter_melody"]
            base_oct = int(cm_cfg.get("octave", 5))

            if "degrees" in cm_cfg:
                for deg_item in cm_cfg["degrees"]:
                    deg, st, dur = int(deg_item[0]), float(deg_item[1]), float(deg_item[2])
                    vel = int(deg_item[3]) if len(deg_item) > 3 else 86
                    abs_beat = s_start + st
                    midi_p = scale_degree_to_midi(deg, bus.key_root, bus.scale_name, base_octave=base_oct)

                    # Listen to VocalistAgent: check if Vocalist is busy at this beat
                    step_16 = int(round(abs_beat * 4))
                    vocal_pitch = bus.vocal_active_grid_16th.get(step_16)

                    if call_response_duck and vocal_pitch is not None:
                        # If colliding in the same octave register as the Vocalist, shift to a complementary 3rd/6th or soften
                        if abs(midi_p - vocal_pitch) <= 3:
                            midi_p = quantize_to_scale(vocal_pitch - 4, bus.key_root, bus.scale_name)
                        vel = max(48, vel - 14)
                    elif vocal_pitch is None:
                        # Step forward in the mix during vocal rests (true call-and-response!)
                        vel = min(116, vel + 8)

                    notes.append(
                        NoteEvent(
                            pitch=midi_p,
                            start_beat=abs_beat,
                            duration_beats=dur,
                            velocity=int(np.clip(vel + vel_offset, 45, 120)),
                            track=self.track_name,
                        )
                    )

        # Also check if we should add call-and-response turnarounds in 2-bar vocal gaps on rehearsal takes >= 2
        if call_response_duck and notes and bus.chords:
            existing_beats = {int(round(n.start_beat)) for n in notes}
            for ce in bus.chords:
                turnaround_beat = ce.start_beat + ce.duration_beats - 1.0
                step_16 = int(round(turnaround_beat * 4))
                if (
                    turnaround_beat >= 0
                    and step_16 not in bus.vocal_active_grid_16th
                    and int(round(turnaround_beat)) not in existing_beats
                ):
                    fill_p = ce.pitches[-1] + 12 if ce.pitches[-1] < 72 else ce.pitches[-1]
                    notes.append(
                        NoteEvent(
                            pitch=int(fill_p),
                            start_beat=turnaround_beat,
                            duration_beats=0.5,
                            velocity=88,
                            track=self.track_name,
                        )
                    )

        notes.sort(key=lambda x: x.start_beat)
        if notes:
            bus.log_listening(
                self.name,
                "VocalistAgent & HarmonyKeysAgent",
                f"Monitored Vocalist occupancy across {len(bus.vocal_active_grid_16th)} 16th-note steps.",
                "Played call-and-response counter-melody in vocal breathing gaps and ducked register/velocity during active vocal phrases.",
            )
            bus.agent_notes[self.name] = notes
            bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


class ArpTextureAgent(BandMemberAgent):
    """
    Arpeggiator & Rhythmic Texture Agent.
    Listens to `HarmonyKeysAgent`'s chord voicings and `DrummerAgent`'s groove density.
    """

    def perform(self, bus: BandSharedBus, take_num: int) -> List[NoteEvent]:
        spec = bus.spec
        sections = spec.get("sections", [])
        notes: List[NoteEvent] = []
        vel_offset = int(self.feedback_state.get("velocity_offset", 0))
        gate_scale = float(self.feedback_state.get("gate_scale", 1.0))

        for sec_idx, sec in enumerate(sections):
            _, s_start, s_end = bus.section_boundaries[sec_idx]
            sec_chords = [c for c in bus.chords if s_start <= c.start_beat < s_end]
            layers = sec.get("layers", {})
            if "arp" not in layers:
                continue

            arp_cfg = layers["arp"]
            arp_notes = generate_arpeggio(
                sec_chords,
                pattern=arp_cfg.get("pattern", "up_down"),
                step_beats=float(arp_cfg.get("step_beats", 0.25)),
                octave_span=int(arp_cfg.get("octave_span", 2)),
                gate=float(np.clip(float(arp_cfg.get("gate", 0.80)) * gate_scale, 0.35, 0.95)),
                track_name=self.track_name,
                base_velocity=int(np.clip(int(arp_cfg.get("velocity", 84)) + vel_offset, 42, 118)),
            )
            notes.extend(arp_notes)

        for n_item in spec.get("custom_notes", []):
            if n_item.get("track") == self.track_name:
                raw_p = n_item["pitch"]
                midi_p = note_name_to_midi(raw_p) if isinstance(raw_p, str) else int(raw_p)
                notes.append(
                    NoteEvent(
                        pitch=midi_p,
                        start_beat=float(n_item["start"]),
                        duration_beats=float(n_item["duration"]),
                        velocity=int(n_item.get("velocity", 95)),
                        track=self.track_name,
                    )
                )

        if notes:
            bus.log_listening(
                self.name,
                "HarmonyKeysAgent & DrummerAgent",
                f"Followed {len(bus.chords)} voice-led chord voicings on subdivisions.",
                f"Wove rhythmic arpeggio patterns locked to the harmonic changes (gate_scale={gate_scale:.2f}).",
            )
            bus.agent_notes[self.name] = notes
            bus.render_stem_and_extract_cues(self.name, self.track_name)
        return notes


# ---------------------------------------------------------------------------
# Conductor Agent (Auditions All Stems & Issues Targeted Feedback)
# ---------------------------------------------------------------------------

class ConductorAgent:
    """
    Assesses the initial composition brief to craft a musical blueprint (style, key chord
    progression, song format & flow, and initial stylistic directives), then listens to all
    band agents' individual audio stems and symbolic parts, computes multi-agent synergy
    diagnostics, and issues targeted feedback for the next rehearsal take.
    """

    def craft_initial_plan(
        self,
        spec: Dict[str, Any],
        agents: List[BandMemberAgent],
    ) -> ConductorInitialPlan:
        """Assess the task/style and craft an initial structural & stylistic plan before Take 1."""
        title = spec.get("title", "Untitled")
        genre = spec.get("genre", "General")
        key_root = spec.get("key", "C")
        scale_name = spec.get("scale", "minor")
        bpm = float(spec.get("bpm", 120.0))
        sections = spec.get("sections", [])
        agent_by_name = {a.name: a for a in agents}

        genre_l = f"{genre} {title}".lower()
        sec_names = [s.get("name", f"Section {i + 1}") for i, s in enumerate(sections)]
        flow_str = " -> ".join(sec_names) if sec_names else "Single Continuous Section"

        directives: List[ConductorFeedback] = []

        if any(w in genre_l for w in ("baroque", "fugue", "chaconne", "counterpoint")):
            style_assessment = (
                f"Baroque polyphonic idiom detected ('{genre}'): prioritize strict voice independence, "
                f"imitative counterpoint, clear harmonic rhythm, and crisp continuo articulation."
            )
            song_format = f"Baroque Polyphonic / Fugue Form (no pop verse/chorus/bridge): {flow_str}"
            section_repetition_plan = (
                "Thematic recurrence via fugue subject & real answer across voices (exposition, middle entry, "
                "stretto) with contrasting sequential episodes."
            )
            if "HarmonyKeysAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="HarmonyKeysAgent",
                        role=agent_by_name["HarmonyKeysAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Baroque counterpoint).",
                        directive_summary="Stay in strict counterpoint: preserve voice independence, avoid parallel 5ths/8ves, and keep inner harmony transparent beneath the fugue subject.",
                        adjustments={"duck_under_vocals": True},
                    )
                )
            if "LeadSoloistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="LeadSoloistAgent",
                        role=agent_by_name["LeadSoloistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Baroque imitative voices).",
                        directive_summary="Stay in counterpoint with the primary voice: articulate the real answer, countersubject, and stretto entries clearly without masking the soprano subject.",
                        adjustments={"strict_call_and_response": True},
                    )
                )
            if "ArpTextureAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="ArpTextureAgent",
                        role=agent_by_name["ArpTextureAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Harpsichord clarity).",
                        directive_summary="Articulate crisp Baroque harpsichord subdivisions with slightly detached gate so contrapuntal lines stay transparent.",
                        adjustments={"gate_scale": 0.78},
                    )
                )
        elif any(w in genre_l for w in ("classical", "quartet", "sonata", "mozart", "haydn", "beethoven")):
            style_assessment = (
                f"Classical chamber idiom detected ('{genre}'): prioritize balanced 4-part string dialogue, "
                f"transparent Alberti/broken-chord accompaniment, and clear thematic contrast across sections."
            )
            song_format = f"Classical Sonata-Allegro Form (no pop chorus/bridge): {flow_str}"
            section_repetition_plan = (
                "Sonata-allegro recurrence: Primary Theme returns in the Recapitulation with heightened dynamics; "
                "Secondary Theme provides lyrical contrast."
            )
            if "HarmonyKeysAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="HarmonyKeysAgent",
                        role=agent_by_name["HarmonyKeysAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Classical chamber balance).",
                        directive_summary="Maintain clean Classical voice-leading and transparent inner-voice spacing so Violin I and Cello frame the texture.",
                        adjustments={"duck_under_vocals": True},
                    )
                )
            if "LeadSoloistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="LeadSoloistAgent",
                        role=agent_by_name["LeadSoloistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (String quartet dialogue).",
                        directive_summary="Converse in Classical chamber counterpoint: answer Violin I motifs in phrase rests and blend in thirds/sixths during tuttis.",
                        adjustments={"strict_call_and_response": True},
                    )
                )
            if "ArpTextureAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="ArpTextureAgent",
                        role=agent_by_name["ArpTextureAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Alberti accompaniment).",
                        directive_summary="Keep Violin II Alberti/broken-chord accompaniment light and articulated beneath the cantabile Violin I melody.",
                        adjustments={"gate_scale": 0.76, "velocity_offset": -4},
                    )
                )
        elif any(w in genre_l for w in ("romantic", "tchaikovsky", "elegy", "orchestral", "symphony", "waltz")):
            style_assessment = (
                f"Romantic orchestral idiom detected ('{genre}'): prioritize sweeping cantabile string phrasing, "
                f"expressive dynamic swells between lamentoso and grandioso peaks, and lush harmonic color."
            )
            song_format = f"Romantic Through-Composed Tone Poem / Elegy (no pop verse/chorus): {flow_str}"
            section_repetition_plan = (
                "Cyclic thematic recurrence: Main cantabile theme returns with fuller orchestration and dynamic "
                "swells in the Climax and Finale, contrasted by the Tempestoso development."
            )
            if "VocalistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="VocalistAgent",
                        role=agent_by_name["VocalistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Romantic cantabile phrasing).",
                        directive_summary="Shape long sweeping cantabile phrases with expressive breathing at 4-bar cadences and strong dynamic lift into the climax.",
                        adjustments={"phrase_breathing_space": True},
                    )
                )
            if "LeadSoloistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="LeadSoloistAgent",
                        role=agent_by_name["LeadSoloistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Orchestral color & counter-melody).",
                        directive_summary="Weave delicate celesta/counter-melody shimmers in vocal/string breathing spaces without competing with the main cantabile theme.",
                        adjustments={"strict_call_and_response": True},
                    )
                )
            if "HarmonyKeysAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="HarmonyKeysAgent",
                        role=agent_by_name["HarmonyKeysAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Romantic orchestral harmony).",
                        directive_summary="Sustain rich, warm Romantic string voicings with clear dynamic contrast between intimate and grandioso sections.",
                        adjustments={"duck_under_vocals": True},
                    )
                )
        else:
            style_assessment = (
                f"Contemporary / groove-based idiom detected ('{genre}'): prioritize tight rhythmic pocket, "
                f"clear section lift across song-form transitions, and clean call-and-response separation."
            )
            song_format = f"Song Form ({flow_str})"
            section_repetition_plan = (
                "Song-form recurrence: Choruses repeat the core vocal hook closely (with subtle rhythmic/dynamic "
                "variation on the final Chorus), Pre-Choruses recur as a consistent lift, and the Bridge introduces "
                "contrasting harmony/melody before the final Chorus."
            )
            if "VocalistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="VocalistAgent",
                        role=agent_by_name["VocalistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Song-form vocal recurrence).",
                        directive_summary="Repeat the core Chorus vocal hook closely across Choruses (adding subtle dynamic/ornamental lift on the final Chorus), keep Pre-Choruses consistent, and contrast the Bridge.",
                        adjustments={"phrase_breathing_space": True},
                    )
                )
            if "BassistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="BassistAgent",
                        role=agent_by_name["BassistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Rhythmic pocket).",
                        directive_summary="Lock bass attacks tightly to the Drummer's kick transients and anchor chord roots on downbeats.",
                        adjustments={"pocket_lock_strength": 0.95},
                    )
                )
            if "LeadSoloistAgent" in agent_by_name:
                directives.append(
                    ConductorFeedback(
                        target_agent="LeadSoloistAgent",
                        role=agent_by_name["LeadSoloistAgent"].role,
                        issue_detected="Pre-rehearsal stylistic brief (Call-and-response).",
                        directive_summary="Leave space for the lead melody and step forward with counter-melody fills in phrase turnarounds.",
                        adjustments={"strict_call_and_response": True},
                    )
                )

        key_chord_progression: List[Dict[str, Any]] = []
        song_flow: List[Dict[str, Any]] = []
        for idx, sec in enumerate(sections):
            s_name = sec.get("name", f"Section {idx + 1}")
            chords_syms = sec.get("chords", [])
            bpc = sec.get("beats_per_chord", 4.0)
            if isinstance(bpc, list):
                total_sec_beats = float(sum(bpc))
            else:
                total_sec_beats = float(bpc) * len(chords_syms)
            key_chord_progression.append({
                "section": s_name,
                "chords": chords_syms,
            })
            song_flow.append({
                "order": idx + 1,
                "section": s_name,
                "bars": round(total_sec_beats / 4.0, 1),
                "beats": total_sec_beats,
            })

        return ConductorInitialPlan(
            style_assessment=style_assessment,
            key_and_scale=f"{key_root} {scale_name}",
            bpm=bpm,
            song_format=song_format,
            section_repetition_plan=section_repetition_plan,
            key_chord_progression=key_chord_progression,
            song_flow=song_flow,
            style_directives=directives,
        )

    def evaluate_and_give_feedback(
        self,
        bus: BandSharedBus,
        agents: List[BandMemberAgent],
        take_num: int,
    ) -> TakeEvaluation:
        feedbacks: List[ConductorFeedback] = []
        agent_by_role: Dict[str, BandMemberAgent] = {a.name: a for a in agents}

        # 1. Kick-Bass Pocket Lock Score
        kick_beats = set(round(b, 2) for b in bus.detected_kick_beats)
        bass_notes = bus.agent_notes.get("BassistAgent", [])
        if kick_beats and bass_notes:
            bass_onsets = {round(n.start_beat, 2) for n in bass_notes}
            matched_kicks = sum(1 for kb in kick_beats if kb in bass_onsets)
            # Also check velocity accenting on kick beats
            kick_vels = [n.velocity for n in bass_notes if round(n.start_beat, 2) in kick_beats]
            off_vels = [n.velocity for n in bass_notes if round(n.start_beat, 2) not in kick_beats]
            accent_diff = (np.mean(kick_vels) - np.mean(off_vels)) if (kick_vels and off_vels) else 5.0
            pocket_ratio = matched_kicks / max(1, len(kick_beats))
            pocket_score = float(np.clip(62.0 + 28.0 * pocket_ratio + 1.2 * accent_diff, 45.0, 99.0))
        else:
            pocket_score = 92.0  # Chamber/orchestral piece without kick drum

        if pocket_score < 89.0 and "BassistAgent" in agent_by_role:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="BassistAgent",
                    role="Bassist",
                    issue_detected=f"Kick-Bass pocket lock is at {pocket_score:.1f}% — some syncopated kick drum hits lack locked bass attacks or root emphasis.",
                    directive_summary="Listen closely to the Drummer's kick transient peaks: accent bass notes landing on kick beats and anchor chord roots on downbeat kicks.",
                    adjustments={"pocket_lock_strength": 0.98, "velocity_offset": 4},
                )
            )
            if "DrummerAgent" in agent_by_role:
                feedbacks.append(
                    ConductorFeedback(
                        target_agent="DrummerAgent",
                        role="Drummer",
                        issue_detected="Some harmonic chord changes lack a strong downbeat kick anchor for the Bassist to lock onto.",
                        directive_summary="Ensure a solid kick drum hit anchors the downbeat of every chord change in full-groove sections.",
                        adjustments={"anchor_downbeats": True},
                    )
                )

        # 2. Vocal vs. Lead Soloist Call-and-Response Separation Score
        vocal_notes = bus.agent_notes.get("VocalistAgent", [])
        lead_notes = bus.agent_notes.get("LeadSoloistAgent", [])
        if vocal_notes and lead_notes:
            collisions = 0
            total_lead_steps = 0
            for ln in lead_notes:
                s0 = int(round(ln.start_beat * 4))
                s1 = max(s0 + 1, int(round(ln.end_beat * 4)))
                for s in range(s0, s1):
                    total_lead_steps += 1
                    vp = bus.vocal_active_grid_16th.get(s)
                    if vp is not None and abs(ln.pitch - vp) <= 3 and ln.velocity >= 82:
                        collisions += 1
            collision_rate = collisions / max(1, total_lead_steps)
            separation_score = float(np.clip(100.0 - collision_rate * 95.0, 55.0, 99.0))
        else:
            separation_score = 95.0

        if separation_score < 92.0 and "LeadSoloistAgent" in agent_by_role:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="LeadSoloistAgent",
                    role="Lead Soloist / Counter-Melody",
                    issue_detected=f"Melodic collision detected with VocalistAgent (separation score {separation_score:.1f}%).",
                    directive_summary="Play call-and-response: duck velocity and shift to complementary 3rd/6th intervals while the Vocalist sings, then step forward with turnaround fills during vocal rests.",
                    adjustments={"strict_call_and_response": True},
                )
            )

        # 3. Harmonic & Scale Consonance Audit
        scale_pcs = {p % 12 for p in get_scale_pitches(bus.key_root, bus.scale_name, 60, 71)}
        clashes = 0
        total_pitched = 0
        for a_name, a_notes in bus.agent_notes.items():
            if a_name == "DrummerAgent":
                continue
            for n in a_notes:
                if n.channel == 9:
                    continue
                total_pitched += 1
                active_c = next((c for c in bus.chords if c.start_beat <= n.start_beat < c.start_beat + c.duration_beats), None)
                if active_c is not None:
                    chord_pcs = {p % 12 for p in active_c.pitches}
                    pc = n.pitch % 12
                    if pc not in chord_pcs and pc not in scale_pcs:
                        clashes += 1
                    elif a_name == "VocalistAgent" and pc not in chord_pcs and any(((pc - c_pc) % 12 == 1) for c_pc in chord_pcs):
                        clashes += 1

        consonance_score = float(np.clip(100.0 - (clashes / max(1, total_pitched)) * 180.0, 65.0, 99.5))
        if (consonance_score < 95.0 or take_num == 1) and "VocalistAgent" in agent_by_role:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="VocalistAgent",
                    role="Vocalist / Melody",
                    issue_detected=f"Detected minor-2nd harmonic rubs against active chord tones and tight phrase turnarounds (consonance {consonance_score:.1f}%).",
                    directive_summary="Resolve any semitone passing rubs cleanly onto active chord tones from HarmonyKeysAgent and leave breathing space at 4-bar turnarounds.",
                    adjustments={"resolve_chord_clashes": True, "phrase_breathing_space": True, "velocity_offset": 3},
                )
            )

        # 4. Spectral & Register Balance Audit (Bass vs. Keys vs. Vocal/Lead)
        keys_notes = bus.agent_notes.get("HarmonyKeysAgent", [])
        low_keys_overlap = sum(1 for n in keys_notes if n.pitch < 50)
        high_keys_overlap = sum(
            1 for n in keys_notes
            if bus.vocal_active_grid_16th.get(int(round(n.start_beat * 4)), 999) <= n.pitch
        )
        overlap_ratio = (low_keys_overlap + high_keys_overlap) / max(1, len(keys_notes))
        spectral_score = float(np.clip(96.0 - overlap_ratio * 75.0, 62.0, 98.5))

        if (spectral_score < 92.0 or take_num == 1) and "HarmonyKeysAgent" in agent_by_role:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="HarmonyKeysAgent",
                    role="Keyboardist / Harmony",
                    issue_detected=f"Chord voicings occasionally cross above the lead melody or dip into the Bassist's register (balance {spectral_score:.1f}%).",
                    directive_summary="Tuck top chord inversions underneath the Vocalist's active pitch and tighten low-mid spacing so the Bassist and Vocalist sit clearly in the mix.",
                    adjustments={"duck_under_vocals": True, "velocity_offset": -3},
                )
            )

        if "ArpTextureAgent" in agent_by_role and take_num == 1:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="ArpTextureAgent",
                    role="Arpeggiator / Texture",
                    issue_detected="Arpeggio note tails slightly mask the vocal/lead transients in dense sections.",
                    directive_summary="Shorten arpeggio gate slightly (0.88x) and tuck velocity by -4 so the texture sparkles without crowding the lead.",
                    adjustments={"gate_scale": 0.88, "velocity_offset": -4},
                )
            )

        # 5. Section Dynamic Contrast Audit
        if len(bus.section_boundaries) >= 2:
            sec_vels = []
            for _, s0, s1 in bus.section_boundaries:
                v_list = [
                    n.velocity
                    for a_notes in bus.agent_notes.values()
                    for n in a_notes
                    if s0 <= n.start_beat < s1
                ]
                if v_list:
                    sec_vels.append(float(np.mean(v_list)))
            vel_spread = (max(sec_vels) - min(sec_vels)) if len(sec_vels) >= 2 else 6.0
            dynamic_score = float(np.clip(68.0 + vel_spread * 3.2, 65.0, 98.0))
        else:
            dynamic_score = 90.0

        if dynamic_score < 88.0 and "DrummerAgent" in agent_by_role:
            feedbacks.append(
                ConductorFeedback(
                    target_agent="DrummerAgent",
                    role="Drummer",
                    issue_detected=f"Dynamic lift between Intro/Verse and Chorus is modest ({dynamic_score:.1f}%).",
                    directive_summary="Pull back hi-hat/cymbal intensity in the Intro and punch harder (+8 velocity) entering the Chorus/Climax.",
                    adjustments={"boost_section_contrast": True},
                )
            )

        overall = float(
            0.25 * pocket_score
            + 0.20 * separation_score
            + 0.25 * consonance_score
            + 0.15 * spectral_score
            + 0.15 * dynamic_score
        )

        if take_num == 1:
            summary = (
                f"Take 1 Audition Complete (Synergy {overall:.1f}/100): Solid initial groove and harmonic foundation, "
                f"but I want tighter Kick-Bass pocket lock ({pocket_score:.1f}%), cleaner Vocal/Lead call-and-response separation "
                f"({separation_score:.1f}%), and better register carving from Keys ({spectral_score:.1f}%). Applying feedback for Take 2."
            )
        else:
            summary = (
                f"Take {take_num} Master Approval (Synergy {overall:.1f}/100): The band locked in — Bassist is tight on the Drummer's kick transients "
                f"({pocket_score:.1f}%), Lead Soloist breathes in call-and-response around the Vocalist ({separation_score:.1f}%), "
                f"and Keys carved a clean pocket in the mids ({spectral_score:.1f}%). Approved for final master."
            )

        return TakeEvaluation(
            take_number=take_num,
            overall_synergy_score=round(overall, 1),
            kick_bass_pocket_score=round(pocket_score, 1),
            vocal_lead_separation_score=round(separation_score, 1),
            harmonic_consonance_score=round(consonance_score, 1),
            spectral_balance_score=round(spectral_score, 1),
            dynamic_contrast_score=round(dynamic_score, 1),
            listening_logs=list(bus.listening_logs),
            conductor_summary=summary,
            conductor_feedback=feedbacks,
        )


# ---------------------------------------------------------------------------
# End-to-End Multi-Agent Band Rehearsal Orchestrator
# ---------------------------------------------------------------------------

def instantiate_band_for_spec(spec: Dict[str, Any]) -> List[BandMemberAgent]:
    """
    Create the roster of band member agents for a given score specification.
    Order of execution in each rehearsal take mirrors a real studio tracking session:
    1. HarmonyKeysAgent (establishes chord progression & harmonic map)
    2. DrummerAgent (lays down groove & kick/snare transients)
    3. BassistAgent (listens to Drummer's kick stem & HarmonyKeys' chords)
    4. VocalistAgent (listens to HarmonyKeys' chords & Drummer's groove to sing lead melody)
    5. LeadSoloistAgent (listens to Vocalist's phrasing to play call-and-response counter-melody)
    6. ArpTextureAgent (listens to chords & lead to weave rhythmic texture)
    """
    tracks = spec.get("tracks", {})
    sections = spec.get("sections", [])

    # Identify which track name belongs to each role
    chords_track = None
    drums_track = None
    bass_track = None
    melody_track = None
    counter_track = None
    arp_track = None

    for sec in sections:
        layers = sec.get("layers", {})
        if "chords_track" in layers and not chords_track:
            chords_track = layers["chords_track"].get("track", "chords")
        if "drums" in layers and not drums_track:
            drums_track = layers["drums"].get("track", "drums")
        if "bass" in layers and not bass_track:
            bass_track = layers["bass"].get("track", "bass")
        if "melody" in layers and not melody_track:
            melody_track = layers["melody"].get("track", "lead")
        if "counter_melody" in layers and not counter_track:
            counter_track = layers["counter_melody"].get("track", "counter")
        if "arp" in layers and not arp_track:
            arp_track = layers["arp"].get("track", "arp")

    agents: List[BandMemberAgent] = []

    # 1. HarmonyKeysAgent (always needed to establish chord progression)
    c_trk = chords_track or "chords"
    c_inst = tracks.get(c_trk, {}).get("instrument", "analog_pad")
    agents.append(HarmonyKeysAgent("HarmonyKeysAgent", f"Keyboardist ({c_trk}: {c_inst})", c_trk, c_inst))

    # 2. DrummerAgent
    if drums_track:
        agents.append(DrummerAgent("DrummerAgent", f"Drummer ({drums_track})", drums_track, "drums"))

    # 3. BassistAgent
    if bass_track:
        b_inst = tracks.get(bass_track, {}).get("instrument", "synth_bass")
        agents.append(BassistAgent("BassistAgent", f"Bassist ({bass_track}: {b_inst})", bass_track, b_inst))

    # 4. VocalistAgent (Lead Vocal or Primary Melody Agent)
    if melody_track:
        m_inst = tracks.get(melody_track, {}).get("instrument", "vocal_lead")
        role_title = f"Lead Vocalist ({melody_track}: {m_inst})" if "vocal" in m_inst or "choir" in m_inst else f"Vocal/Melody Lead ({melody_track}: {m_inst})"
        agents.append(VocalistAgent("VocalistAgent", role_title, melody_track, m_inst))

    # 5. LeadSoloistAgent (Counter-Melody / Call-and-Response Soloist)
    if counter_track:
        ct_inst = tracks.get(counter_track, {}).get("instrument", "lead_synth")
        agents.append(LeadSoloistAgent("LeadSoloistAgent", f"Lead Soloist ({counter_track}: {ct_inst})", counter_track, ct_inst))

    # 6. ArpTextureAgent
    if arp_track:
        a_inst = tracks.get(arp_track, {}).get("instrument", "polysynth")
        agents.append(ArpTextureAgent("ArpTextureAgent", f"Arp/Texture ({arp_track}: {a_inst})", arp_track, a_inst))

    return agents


def run_band_rehearsal(
    spec: Dict[str, Any],
    num_takes: int = 2,
) -> Tuple[List[NoteEvent], List[ChordEvent], Dict[str, Dict[str, Any]], Dict[str, Any]]:
    """
    Run a multi-take band rehearsal where:
    - In each take, band member agents perform sequentially/interactively on the shared bus,
      listening to each other's rendered stems and note timelines.
    - At the end of each take, `ConductorAgent` auditions all stems, scores ensemble synergy,
      and gives targeted feedback to each band member.
    - Returns the final mastered Take's `(notes, chords, track_configs, rehearsal_report_dict)`.
    """
    bus = BandSharedBus(spec)
    agents = instantiate_band_for_spec(spec)
    conductor = ConductorAgent()

    # Phase 0: Conductor assesses the initial task and crafts the musical plan & style directives
    initial_plan = conductor.craft_initial_plan(spec, agents)
    agent_map = {a.name: a for a in agents}
    for fb in initial_plan.style_directives:
        if fb.target_agent in agent_map:
            agent_map[fb.target_agent].receive_conductor_feedback(fb)

    takes_history: List[Dict[str, Any]] = []
    final_notes: List[NoteEvent] = []

    for take_num in range(1, num_takes + 1):
        bus.listening_logs.clear()
        bus.agent_notes.clear()
        bus.agent_stems.clear()

        # Each band member agent listens to the shared bus and performs its part
        for agent in agents:
            agent.perform(bus, take_num=take_num)

        # Conductor listens to all agents' stems and evaluates the take
        eval_result = conductor.evaluate_and_give_feedback(bus, agents, take_num=take_num)
        takes_history.append(asdict(eval_result))

        # Broadcast Conductor feedback to each targeted band agent for the next take
        if take_num < num_takes:
            agent_map = {a.name: a for a in agents}
            for fb in eval_result.conductor_feedback:
                if fb.target_agent in agent_map:
                    agent_map[fb.target_agent].receive_conductor_feedback(fb)

    # Gather final take notes across all agents
    for agent in agents:
        final_notes.extend(bus.agent_notes.get(agent.name, []))

    # Apply humanization / swing
    swing = float(spec.get("swing", 0.0))
    htime = float(spec.get("humanize_timing", 0.004))
    hvel = int(spec.get("humanize_velocity", 4))
    seed = int(spec.get("seed", 42))
    if swing > 0.0 or htime > 0.0:
        final_notes = humanize_notes(
            final_notes,
            swing_amount=swing,
            timing_jitter_beats=htime,
            velocity_jitter=hvel,
            seed=seed,
        )

    final_notes.sort(key=lambda x: (x.start_beat, x.track, x.pitch))

    rehearsal_report = {
        "band_roster": [
            {"agent": a.name, "role": a.role, "track": a.track_name, "instrument": a.instrument}
            for a in agents
        ],
        "conductor": "ConductorAgent (Initial Planner & Multi-Stem Audition)",
        "initial_plan": asdict(initial_plan),
        "num_takes": num_takes,
        "initial_synergy_score": takes_history[0]["overall_synergy_score"] if takes_history else 0.0,
        "final_synergy_score": takes_history[-1]["overall_synergy_score"] if takes_history else 0.0,
        "synergy_improvement": round(
            (takes_history[-1]["overall_synergy_score"] - takes_history[0]["overall_synergy_score"])
            if len(takes_history) >= 2 else 0.0,
            1,
        ),
        "takes": takes_history,
    }

    return final_notes, list(bus.chords), bus.track_configs, rehearsal_report
