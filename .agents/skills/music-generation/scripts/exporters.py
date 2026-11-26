"""
Multi-Format Music Exporters:
- 16-bit / 24-bit Stereo WAV (`.wav`)
- High-bitrate Stereo MP3 via FFmpeg (`.mp3`)
- Zero-dependency Standard MIDI File Format 1 (`.mid`) with multi-track names, tempo, and GM programs
- ABC Notation lead sheet (`.abc`)
- MusicXML 4.0 partwise score (`.musicxml`) compatible with MuseScore, Finale, and Sibelius
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np

from music_engine import (
    ChordEvent,
    NoteEvent,
    NOTE_NAMES_SHARP,
    midi_to_note_name,
)

# General MIDI Program Numbers (0-indexed) for each synth instrument
GM_PROGRAM_MAP: Dict[str, int] = {
    "piano": 0,          # Acoustic Grand Piano
    "epiano": 4,         # Electric Piano 1 (Rhodes)
    "rhodes": 4,
    "bell": 11,          # Vibraphone
    "pluck_guitar": 24,  # Acoustic Guitar (nylon)
    "guitar": 24,
    "harp": 46,          # Orchestral Harp
    "upright_bass": 32,  # Acoustic Bass
    "synth_bass": 38,    # Synth Bass 1
    "bass": 38,
    "sub_bass": 39,      # Synth Bass 2
    "strings": 48,       # String Ensemble 1
    "analog_pad": 89,    # Pad 2 (warm)
    "pad": 89,
    "lead_synth": 81,    # Lead 2 (sawtooth)
    "lead": 81,
    "polysynth": 90,     # Pad 3 (polysynth)
    "arp": 81,
    "vocal_lead": 54,    # Synth Voice / Lead Vocal
    "vocal": 54,
    "vocals": 54,
    "vocal_choir": 52,   # Choir Aahs
    "choir": 52,
}


# ---------------------------------------------------------------------------
# WAV & MP3 Audio Export
# ---------------------------------------------------------------------------

def export_wav(stereo_audio: np.ndarray, output_path: str | Path, sr: int = 44100) -> Path:
    """Write a stereo float32 array in [-1.0, 1.0] to a 16-bit PCM Stereo WAV file."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo_audio, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)

    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return out


def export_mp3(wav_path: str | Path, mp3_path: Optional[str | Path] = None, bitrate: str = "192k") -> Optional[Path]:
    """Convert a WAV file to MP3 using FFmpeg if available on PATH."""
    wav_p = Path(wav_path)
    mp3_p = Path(mp3_path) if mp3_path else wav_p.with_suffix(".mp3")
    if shutil.which("ffmpeg") is None:
        return None
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(wav_p),
        "-codec:a", "libmp3lame", "-b:a", bitrate,
        str(mp3_p),
    ]
    subprocess.run(cmd, check=True)
    return mp3_p


# ---------------------------------------------------------------------------
# Zero-Dependency Standard MIDI File (Format 1) Writer
# ---------------------------------------------------------------------------

def _encode_vlq(value: int) -> bytes:
    """Encode a non-negative integer as a MIDI Variable-Length Quantity (VLQ)."""
    val = max(0, int(value))
    buf = [val & 0x7F]
    val >>= 7
    while val > 0:
        buf.append((val & 0x7F) | 0x80)
        val >>= 7
    buf.reverse()
    return bytes(buf)


def export_midi(
    notes: List[NoteEvent],
    output_path: str | Path,
    bpm: float = 120.0,
    track_configs: Optional[Dict[str, Dict]] = None,
    ticks_per_beat: int = 480,
    time_signature: Tuple[int, int] = (4, 4),
) -> Path:
    """
    Write a multi-track Standard MIDI File (Format 1) with conductor track (tempo + time sig)
    and one track per instrument with General MIDI program numbers.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    track_configs = track_configs or {}

    by_track: Dict[str, List[NoteEvent]] = {}
    for n in notes:
        by_track.setdefault(n.track, []).append(n)

    midi_tracks: List[bytes] = []

    # Track 0: Conductor / Tempo Map
    t0_events = bytearray()
    # Time Signature meta event: FF 58 04 nn dd cc bb
    num, den = time_signature
    den_pow = int(math.log2(den))
    t0_events += _encode_vlq(0) + bytes([0xFF, 0x58, 0x04, num, den_pow, 24, 8])
    # Set Tempo meta event: FF 51 03 tt tt tt (microseconds per quarter note)
    us_per_beat = int(round(60_000_000.0 / max(20.0, bpm)))
    t0_events += _encode_vlq(0) + bytes([0xFF, 0x51, 0x03]) + us_per_beat.to_bytes(3, "big")
    # End of Track
    t0_events += _encode_vlq(0) + bytes([0xFF, 0x2F, 0x00])
    midi_tracks.append(b"MTrk" + struct.pack(">I", len(t0_events)) + bytes(t0_events))

    # Instrument tracks
    next_channel = 0
    for track_name, track_notes in by_track.items():
        cfg = track_configs.get(track_name, {})
        inst = cfg.get("instrument", "polysynth").lower()
        is_drums = (inst == "drums") or any(n.channel == 9 for n in track_notes)

        if is_drums:
            ch = 9
        else:
            ch = next_channel
            next_channel += 1
            if next_channel == 9:
                next_channel = 10
            if next_channel > 15:
                next_channel = 0

        trk_bytes = bytearray()
        # Track Name meta event: FF 03 len text
        name_b = track_name.encode("utf-8")[:64]
        trk_bytes += _encode_vlq(0) + bytes([0xFF, 0x03, len(name_b)]) + name_b

        # Program Change if not percussion
        if not is_drums:
            prog = GM_PROGRAM_MAP.get(inst, 0)
            trk_bytes += _encode_vlq(0) + bytes([0xC0 | ch, prog & 0x7F])

        # Build absolute tick events: (tick, priority, status_byte, data1, data2)
        # priority: 0 for Note Off, 1 for Note On so re-triggered notes don't cut themselves off
        raw_events = []
        for ev in track_notes:
            start_tick = max(0, int(round(ev.start_beat * ticks_per_beat)))
            dur_ticks = max(1, int(round(ev.duration_beats * ticks_per_beat)))
            end_tick = start_tick + dur_ticks
            pitch = int(np.clip(ev.pitch, 0, 127))
            vel = int(np.clip(ev.velocity, 1, 127))
            raw_events.append((start_tick, 1, 0x90 | ch, pitch, vel))
            raw_events.append((end_tick, 0, 0x80 | ch, pitch, 0))

        raw_events.sort(key=lambda x: (x[0], x[1]))

        last_tick = 0
        for tick, _, status, d1, d2 in raw_events:
            delta = max(0, tick - last_tick)
            trk_bytes += _encode_vlq(delta) + bytes([status, d1, d2])
            last_tick = tick

        # End of Track
        trk_bytes += _encode_vlq(0) + bytes([0xFF, 0x2F, 0x00])
        midi_tracks.append(b"MTrk" + struct.pack(">I", len(trk_bytes)) + bytes(trk_bytes))

    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(midi_tracks), ticks_per_beat)
    out.write_bytes(header + b"".join(midi_tracks))
    return out


# ---------------------------------------------------------------------------
# ABC Notation & MusicXML Lead-Sheet Exporters
# ---------------------------------------------------------------------------

def _midi_to_abc_pitch(midi_pitch: int) -> str:
    """Convert MIDI note integer to ABC notation pitch string."""
    pc_map = ["C", "^C", "D", "^D", "E", "F", "^F", "G", "^G", "A", "^A", "B"]
    pc = midi_pitch % 12
    octave = (midi_pitch // 12) - 1
    base = pc_map[pc]
    if octave <= 4:
        downs = 4 - octave
        return base + ("," * downs)
    else:
        base_lower = base.lower()
        ups = octave - 5
        return base_lower + ("'" * ups)


def export_abc_notation(
    notes: List[NoteEvent],
    chords: List[ChordEvent],
    output_path: str | Path,
    title: str = "Composition",
    key_root: str = "C",
    scale_name: str = "major",
    bpm: float = 120.0,
    lead_track: Optional[str] = None,
) -> Path:
    """Export a readable ABC notation lead sheet with chord symbols and melody line."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    non_drum = [n for n in notes if n.channel != 9 and n.track != "drums"]
    if lead_track:
        melody = [n for n in non_drum if n.track == lead_track]
    else:
        melody = [n for n in non_drum if n.track in ("lead", "melody", "guitar", "epiano", "soprano")]
        if not melody:
            melody = non_drum

    melody = sorted(melody, key=lambda x: (x.start_beat, -x.pitch))
    mode_suffix = "m" if "min" in scale_name or scale_name in ("dorian", "phrygian", "aeolian") else ""

    lines = [
        "X:1",
        f"T:{title}",
        "M:4/4",
        "L:1/16",
        f"Q:1/4={int(round(bpm))}",
        f"K:{key_root}{mode_suffix}",
    ]

    chord_by_beat = {int(round(c.start_beat * 4)): c.symbol for c in chords}
    total_beats = max((n.end_beat for n in notes), default=16.0)
    total_16ths = int(round(total_beats * 4))

    # Build monophonic top line on 16th-note grid
    grid: Dict[int, Tuple[int, int]] = {}
    for n in melody:
        step = int(round(n.start_beat * 4))
        dur_16 = max(1, min(16, int(round(n.duration_beats * 4))))
        if step not in grid:
            grid[step] = (n.pitch, dur_16)

    bar_tokens: List[str] = []
    curr_bar: List[str] = []
    s = 0
    while s < total_16ths:
        prefix = f'"{chord_by_beat[s]}"' if s in chord_by_beat else ""
        if s in grid:
            pitch, dur_16 = grid[s]
            # Clamp to bar boundary
            rem_in_bar = 16 - (s % 16)
            dur_16 = min(dur_16, rem_in_bar)
            dur_str = str(dur_16) if dur_16 > 1 else ""
            curr_bar.append(f"{prefix}{_midi_to_abc_pitch(pitch)}{dur_str}")
            s += dur_16
        else:
            curr_bar.append(f"{prefix}z")
            s += 1

        if s % 16 == 0:
            bar_tokens.append(" ".join(curr_bar) + " |")
            curr_bar = []

    for i in range(0, len(bar_tokens), 4):
        lines.append(" ".join(bar_tokens[i : i + 4]))

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def export_musicxml(
    notes: List[NoteEvent],
    output_path: str | Path,
    title: str = "Composition",
    bpm: float = 120.0,
) -> Path:
    """Export a clean MusicXML 4.0 score so the composition opens in MuseScore / Finale / Sibelius."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    step_names = ["C", "C", "D", "D", "E", "F", "F", "G", "G", "A", "A", "B"]
    alters = [0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0]

    by_track: Dict[str, List[NoteEvent]] = {}
    for n in notes:
        if n.channel != 9 and n.track != "drums":
            by_track.setdefault(n.track, []).append(n)

    if not by_track:
        by_track["Melody"] = []

    total_beats = max((n.end_beat for n in notes), default=16.0)
    num_bars = max(1, int(math.ceil(total_beats / 4.0)))

    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">',
        '<score-partwise version="4.0">',
        f'  <work><work-title>{title}</work-title></work>',
        '  <part-list>',
    ]

    track_names = list(by_track.keys())
    for idx, tname in enumerate(track_names, start=1):
        xml.append(f'    <score-part id="P{idx}"><part-name>{tname}</part-name></score-part>')
    xml.append('  </part-list>')

    for idx, tname in enumerate(track_names, start=1):
        xml.append(f'  <part id="P{idx}">')
        t_notes = sorted(by_track[tname], key=lambda x: (x.start_beat, -x.pitch))

        for bar in range(num_bars):
            xml.append(f'    <measure number="{bar + 1}">')
            if bar == 0:
                xml.extend([
                    '      <attributes>',
                    '        <divisions>4</divisions>',
                    '        <key><fifths>0</fifths></key>',
                    '        <time><beats>4</beats><beat-type>4</beat-type></time>',
                    '        <clef><sign>G</sign><line>2</line></clef>',
                    '      </attributes>',
                    f'      <sound tempo="{int(round(bpm))}"/>',
                ])

            bar_start = bar * 4.0
            bar_end = bar_start + 4.0
            bar_ev = [n for n in t_notes if bar_start <= n.start_beat < bar_end]

            # Fill 16 sixteenth-note divisions per measure using top note at each onset
            grid: Dict[int, Tuple[int, int]] = {}
            for ev in bar_ev:
                pos = int(round((ev.start_beat - bar_start) * 4))
                dur = max(1, min(16 - pos, int(round(ev.duration_beats * 4))))
                if 0 <= pos < 16 and pos not in grid:
                    grid[pos] = (ev.pitch, dur)

            div = 0
            while div < 16:
                if div in grid:
                    pitch, dur = grid[div]
                    pc = pitch % 12
                    octv = (pitch // 12) - 1
                    st = step_names[pc]
                    alt = alters[pc]
                    alter_tag = f"<alter>{alt}</alter>" if alt != 0 else ""
                    xml.extend([
                        '      <note>',
                        f'        <pitch><step>{st}</step>{alter_tag}<octave>{octv}</octave></pitch>',
                        f'        <duration>{dur}</duration>',
                        '      </note>',
                    ])
                    div += dur
                else:
                    xml.extend([
                        '      <note><rest/><duration>1</duration></note>',
                    ])
                    div += 1

            xml.append('    </measure>')
        xml.append('  </part>')

    xml.append('</score-partwise>')
    out.write_text("\n".join(xml) + "\n", encoding="utf-8")
    return out
