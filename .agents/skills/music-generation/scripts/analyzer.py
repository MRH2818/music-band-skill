"""
Audio & Score Visual Analyzer and QA Verification Suite.

Generates:
1. A 4-panel visual overview PNG (`_analysis.png`):
   - Multi-Track Piano Roll with chord markers
   - Stereo Waveform & RMS Loudness Envelope
   - Log-Frequency Spectrogram
   - Pitch-Class Distribution Bar Chart (12 semitones)
2. A JSON QA summary (`_qa_report.json`) checking peak dBFS, RMS dBFS, stereo balance,
   clipping status, and in-scale key adherence.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

from music_engine import (
    ChordEvent,
    NoteEvent,
    NOTE_NAMES_SHARP,
    get_scale_pitches,
)


TRACK_PALETTE = [
    "#38bdf8",  # Sky blue
    "#f472b6",  # Pink
    "#a78bfa",  # Purple
    "#34d399",  # Emerald
    "#fbbf24",  # Amber
    "#fb7185",  # Rose
    "#60a5fa",  # Blue
]


def analyze_composition(
    stereo_audio: np.ndarray,
    notes: List[NoteEvent],
    chords: List[ChordEvent],
    output_png: str | Path,
    output_json: Optional[str | Path] = None,
    title: str = "Composition",
    bpm: float = 120.0,
    key_root: str = "C",
    scale_name: str = "major",
    sr: int = 44100,
) -> Dict[str, Any]:
    """
    Compute audio & musical QA metrics and render a 4-panel dark-themed visual dashboard PNG.
    """
    out_png = Path(output_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    # 1. Audio QA metrics
    peak_lin = float(np.max(np.abs(stereo_audio))) if len(stereo_audio) > 0 else 0.0
    peak_db = 20.0 * math.log10(max(peak_lin, 1e-9))
    rms_lin = float(np.sqrt(np.mean(stereo_audio ** 2))) if len(stereo_audio) > 0 else 0.0
    rms_db = 20.0 * math.log10(max(rms_lin, 1e-9))
    crest_db = peak_db - rms_db
    has_nan_or_inf = bool(np.isnan(stereo_audio).any() or np.isinf(stereo_audio).any())
    is_clipping = bool(peak_lin > 1.001)

    # Stereo correlation
    if len(stereo_audio) > 0:
        l_ch = stereo_audio[:, 0]
        r_ch = stereo_audio[:, 1]
        denom = float(np.std(l_ch) * np.std(r_ch))
        stereo_corr = float(np.mean((l_ch - np.mean(l_ch)) * (r_ch - np.mean(r_ch))) / denom) if denom > 1e-9 else 1.0
    else:
        stereo_corr = 1.0

    # 2. Music theory metrics
    non_drum_notes = [n for n in notes if n.channel != 9 and n.track != "drums"]
    scale_pcs = {p % 12 for p in get_scale_pitches(key_root, scale_name, 0, 127)}
    in_scale_count = sum(1 for n in non_drum_notes if (n.pitch % 12) in scale_pcs)
    scale_adherence = float(in_scale_count / max(1, len(non_drum_notes)))

    pc_durations = np.zeros(12, dtype=np.float64)
    for n in non_drum_notes:
        pc_durations[n.pitch % 12] += n.duration_beats
    if pc_durations.sum() > 0:
        pc_durations /= pc_durations.sum()

    duration_sec = len(stereo_audio) / float(sr)
    tracks = sorted({n.track for n in notes})

    report: Dict[str, Any] = {
        "title": title,
        "key": f"{key_root} {scale_name}",
        "bpm": bpm,
        "duration_sec": round(duration_sec, 2),
        "total_notes": len(notes),
        "pitched_notes": len(non_drum_notes),
        "drum_hits": len(notes) - len(non_drum_notes),
        "tracks": tracks,
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
        "crest_factor_db": round(crest_db, 2),
        "stereo_correlation": round(stereo_corr, 3),
        "scale_adherence_ratio": round(scale_adherence, 3),
        "is_clipping": is_clipping,
        "has_nan_or_inf": has_nan_or_inf,
        "status": "PASS" if (not is_clipping and not has_nan_or_inf and rms_db > -40.0) else "WARN",
    }

    if output_json:
        out_j = Path(output_json)
        out_j.parent.mkdir(parents=True, exist_ok=True)
        out_j.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # 3. Render 4-panel Matplotlib Dashboard
    plt.rcParams.update({
        "figure.facecolor": "#0f172a",
        "axes.facecolor": "#1e293b",
        "axes.edgecolor": "#334155",
        "axes.labelcolor": "#e2e8f0",
        "text.color": "#f8fafc",
        "xtick.color": "#94a3b8",
        "ytick.color": "#94a3b8",
        "grid.color": "#334155",
    })

    fig = plt.figure(figsize=(15, 9), dpi=140)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1.0], height_ratios=[1.15, 1.0], hspace=0.32, wspace=0.22)

    fig.suptitle(
        f"{title}  •  {key_root} {scale_name.replace('_', ' ').title()}  •  {int(round(bpm))} BPM  "
        f"•  Peak {peak_db:.1f} dBFS  •  RMS {rms_db:.1f} dBFS",
        fontsize=13,
        fontweight="bold",
        color="#f8fafc",
        y=0.96,
    )

    # Panel 1: Multi-Track Piano Roll
    ax_pr = fig.add_subplot(gs[0, 0])
    track_color_map = {t: TRACK_PALETTE[i % len(TRACK_PALETTE)] for i, t in enumerate(tracks)}
    for n in notes:
        color = "#f97316" if (n.channel == 9 or n.track == "drums") else track_color_map.get(n.track, "#38bdf8")
        alpha = 0.45 + 0.50 * (n.velocity / 127.0)
        rect = patches.FancyBboxPatch(
            (n.start_beat, n.pitch - 0.4),
            max(0.12, n.duration_beats),
            0.8,
            boxstyle="round,pad=0.02,rounding_size=0.1",
            facecolor=color,
            edgecolor="none",
            alpha=alpha,
        )
        ax_pr.add_patch(rect)

    all_pitches = [n.pitch for n in notes] or [48, 72]
    max_beat = max((n.end_beat for n in notes), default=16.0)
    ax_pr.set_xlim(0, max_beat)
    ax_pr.set_ylim(min(all_pitches) - 3, max(all_pitches) + 5)
    ax_pr.set_title("Multi-Track Arrangement Piano Roll", fontsize=11, fontweight="bold", pad=8)
    ax_pr.set_xlabel("Time (Beats)")
    ax_pr.set_ylabel("MIDI Pitch")
    ax_pr.grid(True, linestyle="--", alpha=0.4)

    # Chord annotations along top of piano roll
    top_y = max(all_pitches) + 2.5
    for ce in chords:
        ax_pr.axvline(ce.start_beat, color="#475569", linestyle=":", linewidth=0.8)
        ax_pr.text(
            ce.start_beat + 0.25,
            top_y,
            ce.symbol,
            fontsize=8,
            color="#bae6fd",
            fontweight="bold",
        )

    # Legend for tracks
    legend_handles = [
        patches.Patch(color="#f97316" if t == "drums" else track_color_map[t], label=t)
        for t in tracks
    ]
    ax_pr.legend(handles=legend_handles, loc="lower right", ncol=min(4, len(tracks)), fontsize=8, framealpha=0.7, facecolor="#0f172a")

    # Panel 2: Pitch-Class Distribution
    ax_pc = fig.add_subplot(gs[0, 1])
    x_pcs = np.arange(12)
    bar_colors = ["#38bdf8" if pc in scale_pcs else "#64748b" for pc in range(12)]
    ax_pc.bar(x_pcs, pc_durations * 100.0, color=bar_colors, edgecolor="#0f172a", width=0.68)
    ax_pc.set_xticks(x_pcs)
    ax_pc.set_xticklabels(NOTE_NAMES_SHARP)
    ax_pc.set_title(f"Pitch-Class Profile (Scale Adherence: {scale_adherence * 100:.1f}%)", fontsize=11, fontweight="bold", pad=8)
    ax_pc.set_ylabel("Note Duration Share (%)")
    ax_pc.grid(True, axis="y", linestyle="--", alpha=0.4)

    # Panel 3: Stereo Waveform & RMS Envelope
    ax_wf = fig.add_subplot(gs[1, 0])
    mono = 0.5 * (stereo_audio[:, 0] + stereo_audio[:, 1]) if len(stereo_audio) > 0 else np.zeros(100)
    step_ds = max(1, len(mono) // 2500)
    t_axis = np.arange(0, len(mono), step_ds) / float(sr)
    ax_wf.plot(t_axis, stereo_audio[::step_ds, 0], color="#38bdf8", alpha=0.55, linewidth=0.6, label="Left")
    ax_wf.plot(t_axis, stereo_audio[::step_ds, 1], color="#f472b6", alpha=0.45, linewidth=0.6, label="Right")

    # RMS envelope
    win = max(1, int(0.08 * sr))
    rms_env = np.sqrt(np.convolve(mono ** 2, np.ones(win) / win, mode="same"))
    ax_wf.plot(t_axis, rms_env[::step_ds], color="#fbbf24", linewidth=1.3, label="RMS Envelope")
    ax_wf.set_xlim(0, duration_sec)
    ax_wf.set_ylim(-1.05, 1.05)
    ax_wf.set_title("Mastered Stereo Waveform & Dynamic Contour", fontsize=11, fontweight="bold", pad=8)
    ax_wf.set_xlabel("Time (Seconds)")
    ax_wf.set_ylabel("Amplitude")
    ax_wf.legend(loc="upper right", fontsize=8, framealpha=0.7, facecolor="#0f172a")
    ax_wf.grid(True, linestyle="--", alpha=0.4)

    # Panel 4: Spectrogram
    ax_sp = fig.add_subplot(gs[1, 1])
    f_spec, t_spec, Sxx = signal.spectrogram(mono, fs=sr, nperseg=1024, noverlap=768)
    f_mask = f_spec <= 10000
    Sxx_db = 10.0 * np.log10(np.maximum(Sxx[f_mask, :], 1e-10))
    ax_sp.pcolormesh(t_spec, f_spec[f_mask], Sxx_db, shading="gouraud", cmap="magma", vmin=np.max(Sxx_db) - 70, vmax=np.max(Sxx_db))
    ax_sp.set_yscale("symlog", linthresh=150)
    ax_sp.set_ylim(30, 10000)
    ax_sp.set_title("Frequency Spectrogram (30 Hz – 10 kHz)", fontsize=11, fontweight="bold", pad=8)
    ax_sp.set_xlabel("Time (Seconds)")
    ax_sp.set_ylabel("Frequency (Hz)")

    fig.savefig(str(out_png), bbox_inches="tight", facecolor="#0f172a")
    plt.close(fig)

    return report
