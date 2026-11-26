"""
Music Theory, Chord Progression, Melody, and Drum Pattern Engine.

Standard 12-tone equal temperament (12-TET) composition primitives:
- Scales, modes, and chord symbol parsing (pop, rock, jazz, electronic, classical)
- Smooth voice-leading solver for chord progressions
- Rhythm generators, arpeggiators, basslines, drum grooves, and swing/humanization
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

# ---------------------------------------------------------------------------
# Pitch & Scale Definitions
# ---------------------------------------------------------------------------

NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_NAMES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

PITCH_CLASS_MAP: Dict[str, int] = {
    "C": 0, "B#": 0,
    "C#": 1, "DB": 1, "Db": 1,
    "D": 2,
    "D#": 3, "EB": 3, "Eb": 3,
    "E": 4, "FB": 4, "Fb": 4,
    "F": 5, "E#": 5,
    "F#": 6, "GB": 6, "Gb": 6,
    "G": 7,
    "G#": 8, "AB": 8, "Ab": 8,
    "A": 9,
    "A#": 10, "BB": 10, "Bb": 10,
    "B": 11, "CB": 11, "Cb": 11,
}

SCALE_INTERVALS: Dict[str, List[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "ionian": [0, 2, 4, 5, 7, 9, 11],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "phrygian_dominant": [0, 1, 4, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "lydian_dominant": [0, 2, 4, 6, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues": [0, 3, 5, 6, 7, 10],
    "whole_tone": [0, 2, 4, 6, 8, 10],
    "octatonic_diminished": [0, 2, 3, 5, 6, 8, 9, 11],
    "hirajoshi": [0, 2, 3, 7, 8],
    "insen": [0, 1, 5, 7, 10],
    "chromatic": list(range(12)),
}

CHORD_QUALITIES: Dict[str, List[int]] = {
    "": [0, 4, 7],
    "M": [0, 4, 7],
    "maj": [0, 4, 7],
    "m": [0, 3, 7],
    "min": [0, 3, 7],
    "-": [0, 3, 7],
    "dim": [0, 3, 6],
    "aug": [0, 4, 8],
    "+": [0, 4, 8],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
    "5": [0, 7],
    "6": [0, 4, 7, 9],
    "m6": [0, 3, 7, 9],
    "7": [0, 4, 7, 10],
    "dom7": [0, 4, 7, 10],
    "maj7": [0, 4, 7, 11],
    "M7": [0, 4, 7, 11],
    "m7": [0, 3, 7, 10],
    "min7": [0, 3, 7, 10],
    "mMaj7": [0, 3, 7, 11],
    "dim7": [0, 3, 6, 9],
    "m7b5": [0, 3, 6, 10],
    "halfdim7": [0, 3, 6, 10],
    "7sus4": [0, 5, 7, 10],
    "add9": [0, 4, 7, 14],
    "madd9": [0, 3, 7, 14],
    "9": [0, 4, 7, 10, 14],
    "maj9": [0, 4, 7, 11, 14],
    "m9": [0, 3, 7, 10, 14],
    "11": [0, 4, 7, 10, 14, 17],
    "m11": [0, 3, 7, 10, 14, 17],
    "maj11": [0, 4, 7, 11, 14, 17],
    "13": [0, 4, 7, 10, 14, 21],
    "maj13": [0, 4, 7, 11, 14, 21],
    "m13": [0, 3, 7, 10, 14, 21],
    "7b9": [0, 4, 7, 10, 13],
    "7#9": [0, 4, 7, 10, 15],
    "7alt": [0, 4, 8, 10, 13],
}


# ---------------------------------------------------------------------------
# Core Data Structures
# ---------------------------------------------------------------------------

@dataclass
class NoteEvent:
    """Represents a single musical note with beat position, duration, pitch, and expression."""
    pitch: int                  # MIDI note number (0..127, 60 = C4)
    start_beat: float           # Onset time in quarter-note beats
    duration_beats: float       # Duration in quarter-note beats
    velocity: int = 100         # MIDI velocity (1..127)
    track: str = "default"      # Track identifier
    channel: int = 0            # MIDI channel (0..15, 9 = percussion)
    pan: float = 0.0            # Stereo panning (-1.0 left .. +1.0 right)
    articulation: str = "normal"  # normal, staccato, legato, accent, slide
    lyric: Optional[str] = None

    @property
    def end_beat(self) -> float:
        return self.start_beat + self.duration_beats

    @property
    def freq_hz(self) -> float:
        return midi_to_freq(self.pitch)

    @property
    def note_name(self) -> str:
        return midi_to_note_name(self.pitch)


@dataclass
class ChordEvent:
    """Represents a harmonic chord event along the composition timeline."""
    symbol: str
    root_pc: int
    quality: str
    pitches: List[int]
    start_beat: float
    duration_beats: float
    bass_pc: Optional[int] = None


# ---------------------------------------------------------------------------
# Pitch Conversion Utilities
# ---------------------------------------------------------------------------

def midi_to_freq(midi_note: float, a4_hz: float = 440.0) -> float:
    """Convert a (potentially fractional) MIDI note number to frequency in Hz."""
    return float(a4_hz * (2.0 ** ((midi_note - 69.0) / 12.0)))


def freq_to_midi(freq_hz: float, a4_hz: float = 440.0) -> float:
    """Convert frequency in Hz to fractional MIDI pitch."""
    if freq_hz <= 0:
        return 0.0
    return float(69.0 + 12.0 * math.log2(freq_hz / a4_hz))


def midi_to_note_name(midi_note: int, prefer_flats: bool = False) -> str:
    """Convert integer MIDI note (e.g. 60) to scientific pitch notation (e.g. 'C4')."""
    pc = int(round(midi_note)) % 12
    octave = (int(round(midi_note)) // 12) - 1
    names = NOTE_NAMES_FLAT if prefer_flats else NOTE_NAMES_SHARP
    return f"{names[pc]}{octave}"


def note_name_to_midi(name: str) -> int:
    """Convert scientific pitch notation (e.g. 'C4', 'F#3', 'Bb2') to MIDI note integer."""
    name = name.strip()
    m = re.match(r"^([A-Ga-g][#b]?)(-?\d+)$", name)
    if not m:
        raise ValueError(f"Invalid note name: '{name}'. Expected format like 'C4', 'F#3', 'Bb2'.")
    note_part, oct_part = m.group(1), int(m.group(2))
    note_key = note_part[0].upper() + (note_part[1] if len(note_part) > 1 else "")
    if note_key not in PITCH_CLASS_MAP:
        raise ValueError(f"Unknown pitch class: '{note_key}' in '{name}'.")
    pc = PITCH_CLASS_MAP[note_key]
    return (oct_part + 1) * 12 + pc


def parse_pitch_class(key_str: str) -> int:
    """Parse a pitch class string like 'C', 'F#', 'Bb' into 0..11."""
    s = key_str.strip()
    key = s[0].upper() + (s[1] if len(s) > 1 else "")
    if key not in PITCH_CLASS_MAP:
        raise ValueError(f"Unknown pitch class '{key_str}'")
    return PITCH_CLASS_MAP[key]


def get_scale_pitches(
    root: str | int,
    scale_name: str = "major",
    min_midi: int = 36,
    max_midi: int = 96,
) -> List[int]:
    """Return all MIDI pitches belonging to the given scale within [min_midi, max_midi]."""
    root_pc = parse_pitch_class(root) if isinstance(root, str) else int(root) % 12
    sname = scale_name.lower().replace(" ", "_").replace("-", "_")
    if sname not in SCALE_INTERVALS:
        raise ValueError(f"Unknown scale '{scale_name}'. Available: {sorted(SCALE_INTERVALS.keys())}")
    intervals = set(SCALE_INTERVALS[sname])
    pitches = []
    for midi in range(min_midi, max_midi + 1):
        if (midi - root_pc) % 12 in intervals:
            pitches.append(midi)
    return pitches


def quantize_to_scale(midi_pitch: int, root: str | int, scale_name: str = "major") -> int:
    """Snap an arbitrary MIDI pitch to the nearest pitch in the target scale."""
    scale_pitches = get_scale_pitches(root, scale_name, min_midi=0, max_midi=127)
    if not scale_pitches:
        return midi_pitch
    arr = np.array(scale_pitches)
    idx = int(np.argmin(np.abs(arr - midi_pitch)))
    return int(arr[idx])


def scale_degree_to_midi(
    degree: int,
    root: str | int,
    scale_name: str = "major",
    base_octave: int = 4,
) -> int:
    """
    Convert a 1-indexed scale degree (supports negative or >7 degrees across octaves)
    to a MIDI note number. E.g. degree=1 in C major at base_octave=4 -> 60 (C4).
    """
    root_pc = parse_pitch_class(root) if isinstance(root, str) else int(root) % 12
    sname = scale_name.lower().replace(" ", "_").replace("-", "_")
    intervals = SCALE_INTERVALS.get(sname, SCALE_INTERVALS["major"])
    n = len(intervals)
    zero_idx = degree - 1 if degree > 0 else degree
    oct_shift, deg_idx = divmod(zero_idx, n)
    base_midi = (base_octave + 1) * 12 + root_pc
    return base_midi + oct_shift * 12 + intervals[deg_idx]


# ---------------------------------------------------------------------------
# Chord Parsing, Roman Numerals & Neo-Riemannian Transformations
# ---------------------------------------------------------------------------

ROMAN_MAP = {
    "I": 0, "II": 2, "III": 4, "IV": 5, "V": 7, "VI": 9, "VII": 11,
}


def parse_chord_symbol(
    symbol: str,
    key_root: str | int = "C",
    scale_name: str = "major",
    default_octave: int = 4,
) -> Tuple[int, str, List[int], Optional[int]]:
    """
    Parse either an absolute chord symbol ('Dm9', 'F#m7b5', 'G7alt/B', 'Cmaj9')
    or a Roman numeral symbol ('ii9', 'V13', 'Imaj9', 'bVI', 'iv7')
    into (root_pc, quality, raw_midi_pitches, bass_pc).
    """
    symbol = symbol.strip()
    bass_pc: Optional[int] = None
    if "/" in symbol:
        main_part, bass_part = symbol.split("/", 1)
        symbol = main_part.strip()
        bass_pc = parse_pitch_class(bass_part.strip())

    # Check if Roman Numeral
    roman_match = re.match(r"^([b#]?)(VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)(.*)$", symbol)
    if roman_match:
        accidental, roman_core, suffix = roman_match.groups()
        key_pc = parse_pitch_class(key_root) if isinstance(key_root, str) else int(key_root) % 12
        is_lower = roman_core.islower()
        base_interval = ROMAN_MAP[roman_core.upper()]
        # Adjust interval if minor scale & standard diatonic degrees
        sname = scale_name.lower()
        if "minor" in sname or sname in ("aeolian", "dorian", "phrygian"):
            minor_map = {"I": 0, "II": 2, "III": 3, "IV": 5, "V": 7, "VI": 8, "VII": 10}
            if sname == "dorian":
                minor_map["VI"] = 9
            elif sname == "harmonic_minor":
                minor_map["VII"] = 11
            base_interval = minor_map[roman_core.upper()]

        if accidental == "b":
            base_interval -= 1
        elif accidental == "#":
            base_interval += 1

        root_pc = (key_pc + base_interval) % 12
        if not suffix:
            quality = "m" if is_lower else "maj"
        elif suffix in ("°", "dim"):
            quality = "dim"
        elif suffix in ("°7", "dim7"):
            quality = "dim7"
        elif suffix in ("ø", "ø7", "m7b5"):
            quality = "m7b5"
        else:
            if is_lower and not suffix.startswith(("m", "dim", "half")):
                quality = "m" + suffix
            else:
                quality = suffix
    else:
        # Absolute chord symbol like Dm9, Bbmaj7, F#m7b5
        abs_match = re.match(r"^([A-Ga-g][#b]?)(.*)$", symbol)
        if not abs_match:
            raise ValueError(f"Cannot parse chord symbol: '{symbol}'")
        root_str, quality = abs_match.groups()
        root_pc = parse_pitch_class(root_str)

    if quality not in CHORD_QUALITIES:
        # Fallback normalization
        if quality.startswith("min"):
            quality = "m" + quality[3:]
        if quality not in CHORD_QUALITIES:
            quality = "m" if "m" in quality and "maj" not in quality else "maj"

    intervals = CHORD_QUALITIES[quality]
    base_midi = (default_octave + 1) * 12 + root_pc
    pitches = [base_midi + iv for iv in intervals]
    if bass_pc is not None:
        bass_midi = default_octave * 12 + bass_pc
        pitches = [bass_midi] + [p for p in pitches if p % 12 != bass_pc]

    return root_pc, quality, pitches, bass_pc


def neo_riemannian_transform(root_pc: int, is_minor: bool, operations: str) -> Tuple[int, bool]:
    """
    Apply a sequence of Neo-Riemannian operations ('P', 'L', 'R', 'N', 'S', 'H')
    to a major or minor triad:
    - P (Parallel): C maj <-> C min
    - L (Leading-Tone Exchange): C maj <-> E min
    - R (Relative): C maj <-> A min
    """
    curr_root = root_pc % 12
    curr_minor = is_minor
    for op in operations.upper():
        if op == "P":
            curr_minor = not curr_minor
        elif op == "L":
            curr_root = (curr_root - 4) % 12 if curr_minor else (curr_root + 4) % 12
            curr_minor = not curr_minor
        elif op == "R":
            curr_root = (curr_root + 3) % 12 if curr_minor else (curr_root - 3) % 12
            curr_minor = not curr_minor
        elif op == "N":  # Nebenverwandt (R -> L -> P)
            curr_root, curr_minor = neo_riemannian_transform(curr_root, curr_minor, "RLP")
        elif op == "S":  # Slide (L -> P -> R)
            curr_root, curr_minor = neo_riemannian_transform(curr_root, curr_minor, "LPR")
        elif op == "H":  # Hexatonic Pole (L -> P -> L)
            curr_root, curr_minor = neo_riemannian_transform(curr_root, curr_minor, "LPL")
    return curr_root, curr_minor


# ---------------------------------------------------------------------------
# Cost-Minimizing Voice-Leading Solver
# ---------------------------------------------------------------------------

def generate_voicing_candidates(
    root_pc: int,
    intervals: List[int],
    num_voices: int = 4,
    bass_pc: Optional[int] = None,
    low_midi: int = 45,
    high_midi: int = 79,
) -> List[Tuple[int, ...]]:
    """
    Generate well-spaced closed, drop-2, and open chord voicings within [low_midi, high_midi].
    Ensures the lowest voice plays the bass or root note, and upper voices cover essential chord tones.
    """
    target_pcs = [(root_pc + iv) % 12 for iv in intervals]
    essential_pcs = list(dict.fromkeys(target_pcs))  # preserve order, unique
    if len(essential_pcs) > num_voices:
        # Keep root, 3rd, 7th, and top extension (drop 5th if needed, standard jazz practice)
        fifth_pc = (root_pc + 7) % 12
        filtered = [pc for pc in essential_pcs if pc != fifth_pc]
        essential_pcs = filtered[:num_voices]
    while len(essential_pcs) < num_voices:
        essential_pcs.append(target_pcs[len(essential_pcs) % len(target_pcs)])

    first_bass_pc = bass_pc if bass_pc is not None else root_pc
    bass_candidates = [
        m for m in range(low_midi, min(low_midi + 18, high_midi))
        if m % 12 == first_bass_pc
    ]
    if not bass_candidates:
        bass_candidates = [low_midi + ((first_bass_pc - low_midi) % 12)]

    upper_pool = [
        m for m in range(low_midi + 5, high_midi + 1)
        if m % 12 in set(essential_pcs)
    ]

    candidates: List[Tuple[int, ...]] = []
    # Build combinations for upper voices
    from itertools import combinations
    n_upper = num_voices - 1
    if n_upper <= 0:
        return [(b,) for b in bass_candidates]

    for b in bass_candidates:
        valid_upper = [m for m in upper_pool if m > b + 2]
        for comb in combinations(valid_upper, n_upper):
            voicing = (b,) + comb
            # Check spacing between adjacent upper voices (avoid muddy low intervals or huge gaps)
            diffs = [voicing[i + 1] - voicing[i] for i in range(len(voicing) - 1)]
            if any(d < 2 for d in diffs) or any(d > 14 for d in diffs):
                continue
            # Check pitch class diversity
            voiced_pcs = {v % 12 for v in voicing}
            if len(voiced_pcs) < min(len(set(essential_pcs)), num_voices):
                continue
            candidates.append(voicing)

    # Fallback if tight constraints produced nothing
    if not candidates:
        base = bass_candidates[0]
        fallback = [base]
        for i in range(1, num_voices):
            pc = essential_pcs[i % len(essential_pcs)]
            nxt = fallback[-1] + 1
            while nxt % 12 != pc:
                nxt += 1
            fallback.append(nxt)
        candidates.append(tuple(fallback))

    return candidates[:250]


def voice_transition_cost(prev_v: Tuple[int, ...], next_v: Tuple[int, ...], center_pitch: float = 62.0) -> float:
    """
    Compute voice-leading transition cost between two n-voice chords:
    1. L1 semitone distance across upper voices (smooth horizontal motion)
    2. Heavy penalty for parallel perfect fifths (7 semitones) and parallel octaves (0/12 semitones)
    3. Penalty for voice crossing or extreme register drift
    4. Preference for contrary motion between bass and soprano
    """
    n = min(len(prev_v), len(next_v))
    # Upper voices smoothness (voices 1..n-1)
    upper_motion = sum(abs(next_v[i] - prev_v[i]) for i in range(1, n))
    bass_motion = abs(next_v[0] - prev_v[0]) * 0.35

    cost = upper_motion + bass_motion

    # Check parallel 5ths and parallel octaves between any pair of voices
    for i in range(n):
        for j in range(i + 1, n):
            motion_i = next_v[i] - prev_v[i]
            motion_j = next_v[j] - prev_v[j]
            if motion_i != 0 and motion_i == motion_j:
                prev_iv = (prev_v[j] - prev_v[i]) % 12
                next_iv = (next_v[j] - next_v[i]) % 12
                if prev_iv == 7 and next_iv == 7:
                    cost += 45.0  # Parallel 5th penalty
                elif prev_iv == 0 and next_iv == 0:
                    cost += 55.0  # Parallel 8ve penalty

    # Reward contrary motion between bass (0) and soprano (n-1)
    bass_dir = next_v[0] - prev_v[0]
    sop_dir = next_v[n - 1] - prev_v[n - 1]
    if bass_dir * sop_dir < 0:
        cost -= 1.5

    # Gentle centering pull so voices don't drift endlessly up or down
    mean_upper = sum(next_v[1:]) / max(1, n - 1)
    cost += 0.25 * abs(mean_upper - center_pitch)

    return float(cost)


def voice_lead_progression(
    chord_symbols: List[str],
    key_root: str = "C",
    scale_name: str = "major",
    num_voices: int = 4,
    beats_per_chord: float | List[float] = 4.0,
    low_midi: int = 43,
    high_midi: int = 78,
) -> List[ChordEvent]:
    """
    Solve for the globally optimal voice-led chord sequence using Viterbi / Dynamic Programming
    over candidate voicings for each chord in the progression.
    """
    if not chord_symbols:
        return []

    if isinstance(beats_per_chord, (int, float)):
        durations = [float(beats_per_chord)] * len(chord_symbols)
    else:
        durations = [float(b) for b in beats_per_chord]

    parsed_chords = []
    all_candidates: List[List[Tuple[int, ...]]] = []

    for sym in chord_symbols:
        root_pc, quality, _, bass_pc = parse_chord_symbol(sym, key_root=key_root, scale_name=scale_name)
        intervals = CHORD_QUALITIES.get(quality, [0, 4, 7])
        cands = generate_voicing_candidates(
            root_pc, intervals, num_voices=num_voices, bass_pc=bass_pc, low_midi=low_midi, high_midi=high_midi
        )
        parsed_chords.append((sym, root_pc, quality, bass_pc))
        all_candidates.append(cands)

    # Dynamic programming (Viterbi shortest-path)
    T = len(chord_symbols)
    dp_costs: List[List[float]] = []
    dp_back: List[List[int]] = []

    center_pitch = (low_midi + high_midi) / 2.0 + 2.0
    first_costs = [
        0.3 * abs((sum(v[1:]) / max(1, len(v) - 1)) - center_pitch)
        for v in all_candidates[0]
    ]
    dp_costs.append(first_costs)
    dp_back.append([-1] * len(all_candidates[0]))

    for t in range(1, T):
        prev_cands = all_candidates[t - 1]
        curr_cands = all_candidates[t]
        prev_costs = dp_costs[t - 1]

        curr_costs = []
        curr_back = []
        for c_v in curr_cands:
            best_cost = float("inf")
            best_idx = 0
            for p_idx, p_v in enumerate(prev_cands):
                c = prev_costs[p_idx] + voice_transition_cost(p_v, c_v, center_pitch=center_pitch)
                if c < best_cost:
                    best_cost = c
                    best_idx = p_idx
            curr_costs.append(best_cost)
            curr_back.append(best_idx)
        dp_costs.append(curr_costs)
        dp_back.append(curr_back)

    # Backtrack optimal voicings
    best_last_idx = int(np.argmin(dp_costs[-1]))
    chosen_voicings: List[Tuple[int, ...]] = [()] * T
    idx = best_last_idx
    for t in range(T - 1, -1, -1):
        chosen_voicings[t] = all_candidates[t][idx]
        idx = dp_back[t][idx]

    events: List[ChordEvent] = []
    curr_beat = 0.0
    for t in range(T):
        sym, root_pc, quality, bass_pc = parsed_chords[t]
        dur = durations[t % len(durations)]
        events.append(
            ChordEvent(
                symbol=sym,
                root_pc=root_pc,
                quality=quality,
                pitches=list(chosen_voicings[t]),
                start_beat=curr_beat,
                duration_beats=dur,
                bass_pc=bass_pc,
            )
        )
        curr_beat += dur

    return events


# ---------------------------------------------------------------------------
# Algorithmic Rhythm & Melody Generators (Euclidean, L-System, Markov, Arp)
# ---------------------------------------------------------------------------

def euclidean_rhythm(pulses: int, steps: int, rotation: int = 0) -> List[int]:
    """
    Compute Bjorklund's Euclidean rhythm E(pulses, steps) returning a binary list of length `steps`
    where 1 indicates an onset and 0 indicates a rest, rotated by `rotation` steps.
    """
    if steps <= 0:
        return []
    if pulses <= 0:
        return [0] * steps
    if pulses >= steps:
        return [1] * steps

    pattern = []
    counts = []
    remainders = [pulses]
    divisor = steps - pulses
    level = 0

    while True:
        counts.append(divisor // remainders[level])
        remainders.append(divisor % remainders[level])
        divisor = remainders[level]
        level += 1
        if remainders[level] <= 1:
            break
    counts.append(divisor)

    def build(lvl: int) -> None:
        if lvl == -1:
            pattern.append(0)
        elif lvl == -2:
            pattern.append(1)
        else:
            for _ in range(counts[lvl]):
                build(lvl - 1)
            if remainders[lvl] != 0:
                build(lvl - 2)

    build(level)
    # Find first '1' so canonical Euclidean pattern starts with an onset
    if 1 in pattern:
        first_one = pattern.index(1)
        pattern = pattern[first_one:] + pattern[:first_one]

    if rotation != 0:
        rot = rotation % steps
        pattern = pattern[-rot:] + pattern[:-rot]

    return pattern


def expand_lsystem(axiom: str, rules: Dict[str, str], iterations: int = 3) -> str:
    """Expand a Lindenmayer System (L-System) grammar string for fractal melodic generation."""
    current = axiom
    for _ in range(iterations):
        current = "".join(rules.get(ch, ch) for ch in current)
    return current


def lsystem_melody(
    chord_events: List[ChordEvent],
    key_root: str = "C",
    scale_name: str = "major",
    axiom: str = "A",
    rules: Optional[Dict[str, str]] = None,
    iterations: int = 3,
    step_beats: float = 0.5,
    base_octave: int = 5,
    track_name: str = "lead",
    seed: int = 42,
) -> List[NoteEvent]:
    """
    Translate an L-System string into a musically phrased melody that tracks the underlying
    chord progression while weaving scale degrees and rhythmic motifs.
    """
    rng = np.random.default_rng(seed)
    if rules is None:
        rules = {
            "A": "A+B-A",
            "B": "A++B--",
        }
    seq = expand_lsystem(axiom, rules, iterations=iterations)
    total_beats = sum(c.duration_beats for c in chord_events) if chord_events else 16.0

    notes: List[NoteEvent] = []
    degree = 1
    curr_beat = 0.0
    idx = 0

    while curr_beat < total_beats - 1e-6:
        ch = seq[idx % len(seq)]
        idx += 1

        if ch == "+":
            degree += 1
            continue
        elif ch == "-":
            degree -= 1
            continue
        elif ch == "[":
            degree += 2
            continue
        elif ch == "]":
            degree -= 2
            continue

        # Determine active chord at curr_beat
        active_chord: Optional[ChordEvent] = None
        for ce in chord_events:
            if ce.start_beat <= curr_beat < ce.start_beat + ce.duration_beats:
                active_chord = ce
                break

        dur = step_beats
        if ch in ("B", "C") and curr_beat + step_beats * 2 <= total_beats:
            dur = step_beats * (2.0 if rng.random() < 0.45 else 1.0)
        elif ch == "R":
            curr_beat += step_beats
            continue

        # Compute MIDI note from scale degree
        raw_pitch = scale_degree_to_midi(degree, key_root, scale_name, base_octave=base_octave)
        # Keep in singable register
        while raw_pitch < (base_octave * 12 + 8):
            raw_pitch += 12
            degree += 7
        while raw_pitch > ((base_octave + 2) * 12 + 4):
            raw_pitch -= 12
            degree -= 7

        # On strong beats, gently gravitate toward active chord tones
        is_strong_beat = (abs(curr_beat % 2.0) < 1e-4)
        if active_chord is not None and is_strong_beat:
            chord_pcs = {p % 12 for p in active_chord.pitches}
            if raw_pitch % 12 not in chord_pcs:
                # Find closest chord tone in scale
                candidates = [
                    raw_pitch + delta
                    for delta in (-2, -1, 1, 2, -3, 3)
                    if (raw_pitch + delta) % 12 in chord_pcs
                ]
                if candidates:
                    raw_pitch = candidates[0]

        vel = int(np.clip(92 + (12 if is_strong_beat else 0) + rng.integers(-8, 9), 50, 124))
        notes.append(
            NoteEvent(
                pitch=int(raw_pitch),
                start_beat=curr_beat,
                duration_beats=dur * 0.92,
                velocity=vel,
                track=track_name,
            )
        )
        curr_beat += dur

    return notes


def markov_melody(
    chord_events: List[ChordEvent],
    key_root: str = "C",
    scale_name: str = "dorian",
    rhythm_pulses: int = 9,
    rhythm_steps: int = 16,
    step_beats: float = 0.25,
    base_octave: int = 4,
    style: str = "lyrical",
    track_name: str = "melody",
    seed: int = 101,
) -> List[NoteEvent]:
    """
    Generate a phrased melody using a style-conditioned Markov transition matrix over scale
    intervals combined with Euclidean rhythmic phrasing and harmonic target attraction.
    """
    rng = np.random.default_rng(seed)
    total_beats = sum(c.duration_beats for c in chord_events) if chord_events else 16.0
    euc = euclidean_rhythm(rhythm_pulses, rhythm_steps)

    # Interval step offsets in scale degrees: [-3, -2, -1, 0, +1, +2, +3, +4]
    step_choices = np.array([-3, -2, -1, 0, 1, 2, 3, 4])
    if style == "acid":
        probs = np.array([0.08, 0.14, 0.20, 0.18, 0.18, 0.10, 0.06, 0.06])
    elif style == "baroque":
        probs = np.array([0.04, 0.12, 0.34, 0.04, 0.34, 0.08, 0.04, 0.00])
    else:  # lyrical / jazz / synthwave
        probs = np.array([0.05, 0.12, 0.28, 0.08, 0.28, 0.11, 0.05, 0.03])
    probs = probs / probs.sum()

    notes: List[NoteEvent] = []
    degree = 1
    num_steps = int(round(total_beats / step_beats))

    i = 0
    while i < num_steps:
        if euc[i % len(euc)] == 0:
            i += 1
            continue

        curr_beat = i * step_beats
        # Look ahead for how many empty steps follow to determine legato duration
        run_steps = 1
        while (i + run_steps < num_steps) and (euc[(i + run_steps) % len(euc)] == 0) and run_steps < 4:
            run_steps += 1

        dur = run_steps * step_beats
        active_chord: Optional[ChordEvent] = None
        for ce in chord_events:
            if ce.start_beat <= curr_beat < ce.start_beat + ce.duration_beats:
                active_chord = ce
                break

        delta_deg = int(rng.choice(step_choices, p=probs))
        degree += delta_deg
        # Gravity back towards middle of octave
        if degree > 11:
            degree -= int(rng.integers(2, 5))
        elif degree < -2:
            degree += int(rng.integers(2, 5))

        pitch = scale_degree_to_midi(degree, key_root, scale_name, base_octave=base_octave)

        # Resolve to chord tone on downbeats or long notes
        is_downbeat = abs(curr_beat % 4.0) < 1e-4 or abs(curr_beat % 2.0) < 1e-4
        if active_chord is not None and (is_downbeat or dur >= 1.0):
            chord_pcs = {p % 12 for p in active_chord.pitches}
            if pitch % 12 not in chord_pcs:
                for offset in (-1, 1, -2, 2):
                    if (pitch + offset) % 12 in chord_pcs:
                        pitch += offset
                        break

        gate = 0.55 if (style == "acid" and rng.random() < 0.5) else 0.90
        articulation = "accent" if (is_downbeat or rng.random() < 0.25) else "normal"
        vel = int(np.clip((112 if articulation == "accent" else 88) + rng.integers(-9, 10), 48, 126))

        notes.append(
            NoteEvent(
                pitch=int(pitch),
                start_beat=curr_beat,
                duration_beats=dur * gate,
                velocity=vel,
                track=track_name,
                articulation=articulation,
            )
        )
        i += 1

    return notes


def generate_arpeggio(
    chord_events: List[ChordEvent],
    pattern: str = "up_down",
    step_beats: float = 0.25,
    octave_span: int = 2,
    gate: float = 0.82,
    track_name: str = "arp",
    base_velocity: int = 86,
) -> List[NoteEvent]:
    """
    Generate an expressive arpeggiator sequence across a voice-led chord progression.
    Patterns: 'up', 'down', 'up_down', 'pinky_thumb', 'inside_out', 'alberti'.
    """
    notes: List[NoteEvent] = []
    for ce in chord_events:
        base_pitches = sorted(ce.pitches)
        # Exclude duplicate pitch classes if too dense, or expand across octaves
        expanded: List[int] = []
        for oct_idx in range(octave_span):
            for p in base_pitches:
                cand = p + 12 * oct_idx
                if cand not in expanded:
                    expanded.append(cand)
        expanded.sort()
        if not expanded:
            continue

        if pattern == "down":
            seq = list(reversed(expanded))
        elif pattern == "up_down":
            seq = expanded + (list(reversed(expanded[1:-1])) if len(expanded) > 2 else [])
        elif pattern == "alberti":
            low = expanded[0]
            mid = expanded[min(1, len(expanded) - 1)]
            high = expanded[min(2, len(expanded) - 1)]
            seq = [low, high, mid, high]
        elif pattern == "pinky_thumb":
            top = expanded[-1]
            seq = []
            for p in expanded[:-1]:
                seq.extend([p, top])
            if not seq:
                seq = expanded
        else:  # "up"
            seq = expanded

        n_steps = int(round(ce.duration_beats / step_beats))
        for s in range(n_steps):
            beat = ce.start_beat + s * step_beats
            pitch = seq[s % len(seq)]
            # Dynamic accent on beat pulse
            accent = 14 if (s % 4 == 0) else (6 if (s % 2 == 0) else -4)
            vel = int(np.clip(base_velocity + accent, 40, 125))
            notes.append(
                NoteEvent(
                    pitch=int(pitch),
                    start_beat=beat,
                    duration_beats=step_beats * gate,
                    velocity=vel,
                    track=track_name,
                )
            )
    return notes


def generate_bassline(
    chord_events: List[ChordEvent],
    key_root: str = "C",
    scale_name: str = "minor",
    style: str = "driving_16th",
    octave: int = 2,
    track_name: str = "bass",
    seed: int = 77,
) -> List[NoteEvent]:
    """
    Generate a style-aware bassline locked to the harmonic progression.
    Styles: 'driving_16th' (Synthwave/Cyberpunk), 'walking_jazz', 'sub_drone', 'boom_bap', 'baroque_continuo'.
    """
    rng = np.random.default_rng(seed)
    notes: List[NoteEvent] = []
    base_c = (octave + 1) * 12

    for idx, ce in enumerate(chord_events):
        target_pc = ce.bass_pc if ce.bass_pc is not None else ce.root_pc
        root_midi = base_c + target_pc
        if root_midi > base_c + 9:
            root_midi -= 12
        fifth_midi = root_midi + 7
        octave_midi = root_midi + 12

        next_root_midi = root_midi
        if idx + 1 < len(chord_events):
            nxt = chord_events[idx + 1]
            nxt_pc = nxt.bass_pc if nxt.bass_pc is not None else nxt.root_pc
            next_root_midi = base_c + nxt_pc
            if next_root_midi > base_c + 9:
                next_root_midi -= 12

        if style == "driving_16th":
            step = 0.25
            n_steps = int(round(ce.duration_beats / step))
            for s in range(n_steps):
                b = ce.start_beat + s * step
                if s % 4 == 0:
                    p = root_midi
                    vel = 115
                elif s % 4 == 2:
                    p = octave_midi
                    vel = 102
                elif s == n_steps - 1:
                    p = fifth_midi
                    vel = 96
                else:
                    p = root_midi
                    vel = 90
                notes.append(
                    NoteEvent(
                        pitch=int(p),
                        start_beat=b,
                        duration_beats=step * 0.78,
                        velocity=vel,
                        track=track_name,
                    )
                )

        elif style == "walking_jazz":
            n_quarters = max(1, int(round(ce.duration_beats)))
            third_offset = 3 if "m" in ce.quality and "maj" not in ce.quality else 4
            chord_tones = [root_midi, root_midi + third_offset, fifth_midi, root_midi + 10]
            for q in range(n_quarters):
                b = ce.start_beat + q * 1.0
                if q == 0:
                    p = root_midi
                    vel = 106
                elif q == n_quarters - 1:
                    # Chromatic approach note to next chord root!
                    approach = next_root_midi - 1 if rng.random() < 0.5 else next_root_midi + 1
                    p = approach
                    vel = 94
                else:
                    p = chord_tones[q % len(chord_tones)]
                    vel = 98
                notes.append(
                    NoteEvent(
                        pitch=int(p),
                        start_beat=b,
                        duration_beats=0.92,
                        velocity=vel,
                        track=track_name,
                    )
                )

        elif style == "boom_bap":
            # Syncopated groove locked to kick beats (0.0, 1.5, 2.5)
            pattern_offsets = [(0.0, 1.25, root_midi, 110), (1.5, 0.75, fifth_midi, 94), (2.5, 1.25, root_midi, 104)]
            for offset, dur, p, vel in pattern_offsets:
                if offset < ce.duration_beats:
                    actual_dur = min(dur, ce.duration_beats - offset)
                    notes.append(
                        NoteEvent(
                            pitch=int(p),
                            start_beat=ce.start_beat + offset,
                            duration_beats=actual_dur * 0.9,
                            velocity=vel,
                            track=track_name,
                        )
                    )

        elif style == "baroque_continuo":
            # Moving eighth-note basso continuo line
            step = 0.5
            n_steps = int(round(ce.duration_beats / step))
            third_iv = 3 if "m" in ce.quality and "maj" not in ce.quality else 4
            pattern_pitches = [
                root_midi,
                root_midi + 12,
                root_midi + third_iv + 12,
                fifth_midi + 12,
                root_midi + 12,
                fifth_midi,
                root_midi + third_iv,
                 (next_root_midi - 1 if next_root_midi != root_midi else fifth_midi),
            ]
            for s in range(n_steps):
                b = ce.start_beat + s * step
                p = pattern_pitches[s % len(pattern_pitches)]
                p = quantize_to_scale(p, key_root, scale_name) if s < n_steps - 1 else p
                vel = 98 if (s % 2 == 0) else 86
                notes.append(
                    NoteEvent(
                        pitch=int(p),
                        start_beat=b,
                        duration_beats=step * 0.88,
                        velocity=vel,
                        track=track_name,
                    )
                )

        else:  # "sub_drone"
            notes.append(
                NoteEvent(
                    pitch=int(root_midi),
                    start_beat=ce.start_beat,
                    duration_beats=ce.duration_beats * 0.97,
                    velocity=105,
                    track=track_name,
                )
            )

    return notes


# ---------------------------------------------------------------------------
# Drum Pattern Generator & Humanization
# ---------------------------------------------------------------------------

# General MIDI Drum Map Constants
DRUM_KICK = 36
DRUM_RIM = 37
DRUM_SNARE = 38
DRUM_CLAP = 39
DRUM_CLOSED_HAT = 42
DRUM_LOW_TOM = 45
DRUM_OPEN_HAT = 46
DRUM_MID_TOM = 47
DRUM_CRASH = 49
DRUM_RIDE = 51


def generate_drum_groove(
    total_beats: float,
    style: str = "synthwave",
    track_name: str = "drums",
    seed: int = 42,
) -> List[NoteEvent]:
    """
    Generate multi-layered drum kit patterns with velocity dynamics, fills at 8-bar boundaries,
    and Euclidean or genre-authentic groove templates.
    """
    rng = np.random.default_rng(seed)
    notes: List[NoteEvent] = []
    step = 0.25  # 16th note resolution
    total_steps = int(round(total_beats / step))

    if style == "synthwave":
        for s in range(total_steps):
            beat = s * step
            bar_step = s % 16
            bar_idx = s // 16
            is_fill_bar = (bar_idx % 4 == 3) and (bar_step >= 12)

            # Kick on 1 and 3 + syncopated pickup on step 14
            if bar_step in (0, 8) or (bar_step == 14 and bar_idx % 2 == 1):
                notes.append(NoteEvent(DRUM_KICK, beat, 0.25, 120, track=track_name, channel=9))
            # Big gated snare on 2 and 4
            if bar_step in (4, 12):
                notes.append(NoteEvent(DRUM_SNARE, beat, 0.25, 118, track=track_name, channel=9))
                notes.append(NoteEvent(DRUM_CLAP, beat, 0.25, 96, track=track_name, channel=9))
            # 16th hi-hats
            if not is_fill_bar:
                if bar_step % 4 == 2:
                    notes.append(NoteEvent(DRUM_OPEN_HAT, beat, 0.25, 92, track=track_name, channel=9))
                else:
                    vel = 95 if (bar_step % 2 == 0) else 72
                    notes.append(NoteEvent(DRUM_CLOSED_HAT, beat, 0.15, vel, track=track_name, channel=9))
            else:
                # Classic 80s tom roll fill
                tom_pitch = DRUM_MID_TOM if bar_step in (12, 13) else DRUM_LOW_TOM
                notes.append(NoteEvent(tom_pitch, beat, 0.22, 114, track=track_name, channel=9))

            if bar_step == 0 and (bar_idx % 4 == 0):
                notes.append(NoteEvent(DRUM_CRASH, beat, 1.0, 102, track=track_name, channel=9))

    elif style == "lofi_chillhop":
        for s in range(total_steps):
            beat = s * step
            bar_step = s % 16
            # Boom-bap dusty kick
            if bar_step in (0, 7, 10):
                vel = 112 if bar_step == 0 else 94
                notes.append(NoteEvent(DRUM_KICK, beat, 0.25, vel, track=track_name, channel=9))
            # Laid-back rim/snare on 2 and 4 + ghost note
            if bar_step in (4, 12):
                notes.append(NoteEvent(DRUM_SNARE, beat + 0.03, 0.25, 102, track=track_name, channel=9))
                notes.append(NoteEvent(DRUM_RIM, beat + 0.03, 0.2, 88, track=track_name, channel=9))
            elif bar_step == 15 and rng.random() < 0.65:
                notes.append(NoteEvent(DRUM_SNARE, beat, 0.15, 58, track=track_name, channel=9))
            # 8th hats with lazy velocity
            if bar_step % 2 == 0:
                vel = int(np.clip(78 + (10 if bar_step % 4 == 0 else -8) + rng.integers(-6, 7), 45, 100))
                notes.append(NoteEvent(DRUM_CLOSED_HAT, beat, 0.18, vel, track=track_name, channel=9))

    elif style == "euclidean_idm":
        # Polymetric Euclidean layers: Kick E(5, 16), Snare/Rim E(3, 16, rot=4), Hats E(11, 16), Perc E(7, 12)
        k_pat = euclidean_rhythm(5, 16, rotation=0)
        s_pat = euclidean_rhythm(3, 16, rotation=4)
        h_pat = euclidean_rhythm(11, 16, rotation=1)
        p_pat = euclidean_rhythm(7, 12, rotation=2)

        for s in range(total_steps):
            beat = s * step
            if k_pat[s % 16]:
                notes.append(NoteEvent(DRUM_KICK, beat, 0.22, 118, track=track_name, channel=9))
            if s_pat[s % 16]:
                notes.append(NoteEvent(DRUM_SNARE, beat, 0.22, 110, track=track_name, channel=9))
            if h_pat[s % 16]:
                hat = DRUM_OPEN_HAT if (s % 7 == 0) else DRUM_CLOSED_HAT
                notes.append(NoteEvent(hat, beat, 0.12, int(rng.integers(70, 108)), track=track_name, channel=9))
            if p_pat[s % 12]:
                notes.append(NoteEvent(DRUM_RIM, beat, 0.12, int(rng.integers(68, 102)), track=track_name, channel=9))

    return notes


def humanize_notes(
    notes: List[NoteEvent],
    swing_amount: float = 0.0,
    timing_jitter_beats: float = 0.008,
    velocity_jitter: int = 5,
    seed: int = 42,
) -> List[NoteEvent]:
    """
    Apply groove swing (delays off-beat 16th notes) and organic micro-timing/velocity variation.
    `swing_amount`: 0.0 (straight) to 0.35 (heavy MPC/Dilla triplet swing).
    """
    rng = np.random.default_rng(seed)
    out: List[NoteEvent] = []
    for n in notes:
        new_beat = n.start_beat
        # Check if note falls on an off-beat 16th note (e.g., 0.25, 0.75, 1.25, 1.75)
        rem = (new_beat / 0.25) % 2.0
        if abs(rem - 1.0) < 0.15 and swing_amount > 0:
            new_beat += swing_amount * 0.25

        if timing_jitter_beats > 0:
            new_beat += float(rng.normal(0.0, timing_jitter_beats))
        new_beat = max(0.0, new_beat)

        new_vel = n.velocity
        if velocity_jitter > 0:
            new_vel = int(np.clip(new_vel + int(rng.integers(-velocity_jitter, velocity_jitter + 1)), 20, 127))

        out.append(
            NoteEvent(
                pitch=n.pitch,
                start_beat=new_beat,
                duration_beats=n.duration_beats,
                velocity=new_vel,
                track=n.track,
                channel=n.channel,
                pan=n.pan,
                articulation=n.articulation,
                lyric=n.lyric,
            )
        )
    return out
