"""
Audio Synthesis, Instrument Patches, Effects, and Mixing Engine (44.1 kHz Stereo).

Implements clean, musical instruments and studio mixing effects in NumPy/SciPy:
- Instruments:
  - `analog_pad`: Warm stereo detuned saw pad with low-pass filter sweep
  - `polysynth`: Punchy polyphonic synth keys
  - `epiano`: Classic FM electric piano (Rhodes style) with bell tine and tremolo
  - `piano`: Acoustic-style multi-harmonic piano with velocity-sensitive brightness
  - `pluck_guitar`: Karplus-Strong plucked acoustic/nylon string
  - `lead_synth`: Expressive mono/poly lead with subtle vibrato and filter envelope
  - `sub_bass`: Clean sub bass with warm 2nd/3rd harmonic saturation
  - `synth_bass`: Punchy resonant saw/square bass for electronic & pop tracks
  - `upright_bass`: Warm acoustic plucked upright bass for jazz & lo-fi
  - `strings`: Lush orchestral string ensemble with slow attack and stereo chorus
  - `bell`: Clean FM bell / vibraphone chime
  - `drums`: Full drum kit (kick, snare, rimshot, clap, closed/open hi-hats, toms, crash)
- Studio Mixing & Mastering:
  - Stereo chorus, tempo-synced delay, algorithmic stereo reverb
  - Kick-triggered sidechain ducking
  - Soft saturation, EQ tilt, and clean lookahead peak limiter
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
import numpy as np
from scipy import signal

from music_engine import (
    NoteEvent,
    midi_to_freq,
    DRUM_KICK,
    DRUM_RIM,
    DRUM_SNARE,
    DRUM_CLAP,
    DRUM_CLOSED_HAT,
    DRUM_LOW_TOM,
    DRUM_OPEN_HAT,
    DRUM_MID_TOM,
    DRUM_CRASH,
    DRUM_RIDE,
)

SAMPLE_RATE = 44100


# ---------------------------------------------------------------------------
# Envelopes & Oscillators
# ---------------------------------------------------------------------------

def adsr_envelope(
    num_samples: int,
    note_samples: int,
    attack_s: float = 0.01,
    decay_s: float = 0.15,
    sustain_level: float = 0.7,
    release_s: float = 0.2,
    sr: int = SAMPLE_RATE,
    exp_curve: float = 1.5,
) -> np.ndarray:
    """Generate a smooth ADSR envelope of length `num_samples` where note-off occurs at `note_samples`."""
    if num_samples <= 0:
        return np.zeros(0, dtype=np.float32)

    a_len = max(1, int(attack_s * sr))
    d_len = max(1, int(decay_s * sr))
    note_samples = max(1, min(note_samples, num_samples))

    env = np.zeros(num_samples, dtype=np.float64)

    # Attack
    a_end = min(a_len, note_samples)
    env[:a_end] = np.linspace(0.0, 1.0, a_end, endpoint=False) ** (1.0 / max(1.0, exp_curve * 0.7))

    # Decay
    if note_samples > a_end:
        d_end = min(a_end + d_len, note_samples)
        decay_curve = np.linspace(1.0, 0.0, d_end - a_end, endpoint=False) ** exp_curve
        env[a_end:d_end] = sustain_level + (1.0 - sustain_level) * decay_curve

        # Sustain
        if note_samples > d_end:
            env[d_end:note_samples] = sustain_level

    # Release
    rel_start_val = float(env[note_samples - 1]) if note_samples > 0 else sustain_level
    r_avail = num_samples - note_samples
    if r_avail > 0:
        r_len = min(r_avail, max(1, int(release_s * sr)))
        rel_curve = (np.linspace(1.0, 0.0, r_len, endpoint=True) ** exp_curve) * rel_start_val
        env[note_samples : note_samples + r_len] = rel_curve

    return env.astype(np.float32)


def polyblep(t: np.ndarray, dt: float) -> np.ndarray:
    """PolyBLEP residual for band-limited sawtooth and square waveforms."""
    out = np.zeros_like(t)
    mask1 = t < dt
    t1 = t[mask1] / dt
    out[mask1] = t1 + t1 - t1 * t1 - 1.0

    mask2 = t > (1.0 - dt)
    t2 = (t[mask2] - 1.0) / dt
    out[mask2] = t2 * t2 + t2 + t2 + 1.0
    return out


def osc_saw(freq: float, num_samples: int, sr: int = SAMPLE_RATE, phase0: float = 0.0) -> np.ndarray:
    """Anti-aliased PolyBLEP sawtooth oscillator."""
    dt = freq / float(sr)
    if dt >= 0.5 or dt <= 0.0:
        t = np.arange(num_samples, dtype=np.float64) / sr
        return np.sin(2.0 * np.pi * freq * t).astype(np.float32)
    phases = (phase0 + np.arange(num_samples, dtype=np.float64) * dt) % 1.0
    raw = 2.0 * phases - 1.0
    raw -= polyblep(phases, dt)
    return raw.astype(np.float32)


def osc_square(freq: float, num_samples: int, duty: float = 0.5, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Anti-aliased PolyBLEP pulse/square wave oscillator."""
    dt = freq / float(sr)
    if dt >= 0.5 or dt <= 0.0:
        t = np.arange(num_samples, dtype=np.float64) / sr
        return np.sin(2.0 * np.pi * freq * t).astype(np.float32)
    phases = (np.arange(num_samples, dtype=np.float64) * dt) % 1.0
    raw = np.where(phases < duty, 1.0, -1.0)
    raw += polyblep(phases, dt)
    phases_shifted = (phases - duty + 1.0) % 1.0
    raw -= polyblep(phases_shifted, dt)
    return raw.astype(np.float32)


def osc_triangle(freq: float, num_samples: int, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Clean band-limited triangle wave via integrated square or additive harmonics."""
    t = np.arange(num_samples, dtype=np.float64) / sr
    out = np.zeros_like(t)
    k = 1
    while k * freq < sr * 0.45 and k <= 19:
        sign = -1.0 if ((k - 1) // 2) % 2 == 1 else 1.0
        out += sign * (1.0 / (k * k)) * np.sin(2.0 * np.pi * (k * freq) * t)
        k += 2
    out *= 8.0 / (np.pi ** 2)
    return out.astype(np.float32)


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------

def lowpass_filter(audio: np.ndarray, cutoff_hz: float, q: float = 0.707, sr: int = SAMPLE_RATE) -> np.ndarray:
    """2-pole biquad low-pass filter with resonance `q`."""
    nyq = 0.5 * sr
    c = float(np.clip(cutoff_hz, 30.0, nyq * 0.92))
    w0 = 2.0 * math.pi * c / sr
    alpha = math.sin(w0) / (2.0 * max(0.25, q))
    cos_w0 = math.cos(w0)

    b0 = (1.0 - cos_w0) / 2.0
    b1 = 1.0 - cos_w0
    b2 = (1.0 - cos_w0) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha

    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, audio).astype(np.float32)


def time_varying_lowpass(
    audio: np.ndarray,
    cutoff_env_hz: np.ndarray,
    resonance: float = 0.35,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """
    Fast block-interpolated resonant low-pass filter for dynamic synth filter envelopes
    (e.g. punchy bass plucks, acid squelches, and sweeping pads).
    """
    block_size = 256
    n = len(audio)
    out = np.zeros(n, dtype=np.float32)
    q = 0.707 + 3.5 * float(np.clip(resonance, 0.0, 0.95))
    nyq = 0.5 * sr
    zi = np.zeros(2, dtype=np.float64)

    for start in range(0, n, block_size):
        end = min(start + block_size, n)
        c = float(np.clip(np.mean(cutoff_env_hz[start:end]), 40.0, nyq * 0.90))
        w0 = 2.0 * math.pi * c / sr
        alpha = math.sin(w0) / (2.0 * q)
        cos_w0 = math.cos(w0)
        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha

        b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
        a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
        chunk, zi = signal.lfilter(b, a, audio[start:end], zi=zi)
        out[start:end] = chunk.astype(np.float32)

    return out


def highpass_filter(audio: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Clean 2nd-order Butterworth high-pass filter."""
    nyq = 0.5 * sr
    c = float(np.clip(cutoff_hz / nyq, 0.0005, 0.95))
    sos = signal.butter(2, c, btype="highpass", output="sos")
    return signal.sosfilt(sos, audio).astype(np.float32)


# ---------------------------------------------------------------------------
# Instrument Note Renderers (Returns stereo array of shape (N, 2))
# ---------------------------------------------------------------------------

def pan_mono_to_stereo(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Constant-power stereo panning (-1.0 left to +1.0 right)."""
    p = float(np.clip(pan, -1.0, 1.0))
    angle = (p + 1.0) * (math.pi / 4.0)
    left_gain = math.cos(angle)
    right_gain = math.sin(angle)
    stereo = np.empty((len(mono), 2), dtype=np.float32)
    stereo[:, 0] = mono * left_gain
    stereo[:, 1] = mono * right_gain
    return stereo


def synth_epiano(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Warm FM Electric Piano (Rhodes style) with bell tine transient and stereo auto-pan tremolo."""
    rel_samples = int(0.35 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Carrier + body modulator (1:1 ratio) + tine modulator (14:1 ratio with fast decay)
    mod1_env = np.exp(-t * 2.2) * (0.8 + 1.4 * vel_norm)
    mod2_env = np.exp(-t * 14.0) * (0.15 + 0.65 * (vel_norm ** 1.5))

    mod1 = mod1_env * np.sin(2.0 * np.pi * freq * t)
    mod2 = mod2_env * np.sin(2.0 * np.pi * (freq * 7.0) * t)
    carrier = np.sin(2.0 * np.pi * freq * t + mod1 + mod2)
    warm_sub = 0.35 * np.sin(2.0 * np.pi * freq * t)

    amp_env = adsr_envelope(total, note_samples, attack_s=0.004, decay_s=1.2, sustain_level=0.35, release_s=0.32, sr=sr)
    mono = (carrier + warm_sub) * amp_env * (0.35 + 0.65 * vel_norm) * 0.55

    # Subtle stereo tremolo
    trem_l = 1.0 + 0.14 * np.sin(2.0 * np.pi * 4.2 * t)
    trem_r = 1.0 - 0.14 * np.sin(2.0 * np.pi * 4.2 * t)
    base_st = pan_mono_to_stereo(mono.astype(np.float32), pan=pan)
    base_st[:, 0] *= trem_l.astype(np.float32)
    base_st[:, 1] *= trem_r.astype(np.float32)
    return base_st


def synth_piano(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Expressive acoustic-style grand piano model with inharmonic partials and hammer attack."""
    rel_samples = int(0.40 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Slightly detuned unison string pair + harmonic partials with faster decay for higher partials
    inharmonicity = 0.00015
    sig = np.zeros(total, dtype=np.float64)
    partial_weights = [1.0, 0.55, 0.30, 0.18, 0.10, 0.06, 0.035]
    for k_idx, w in enumerate(partial_weights):
        k = k_idx + 1
        p_freq = freq * k * math.sqrt(1.0 + inharmonicity * (k * k))
        if p_freq >= sr * 0.44:
            break
        decay_rate = (1.1 + 0.55 * k) * (1.0 + freq / 900.0)
        p_env = np.exp(-t * decay_rate)
        brightness_scale = (vel_norm ** (0.35 * k_idx))
        sig += w * brightness_scale * p_env * (
            np.sin(2.0 * np.pi * p_freq * t) + 0.5 * np.sin(2.0 * np.pi * (p_freq * 1.0007) * t + 0.4)
        )

    # Subtle wooden hammer thump on attack
    hammer_len = min(total, int(0.018 * sr))
    rng = np.random.default_rng(int(freq * 100) % 10000)
    hammer = rng.normal(0.0, 0.12 * vel_norm, hammer_len) * np.exp(-np.linspace(0, 6, hammer_len))
    sig[:hammer_len] += hammer

    amp_env = adsr_envelope(total, note_samples, attack_s=0.003, decay_s=1.4, sustain_level=0.25, release_s=0.35, sr=sr)
    mono = (sig * amp_env * (0.3 + 0.7 * vel_norm) * 0.42).astype(np.float32)
    mono = lowpass_filter(mono, cutoff_hz=1200.0 + 4800.0 * vel_norm, q=0.707, sr=sr)
    return pan_mono_to_stereo(mono, pan=pan)


def synth_analog_pad(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Lush stereo unison detuned analog saw pad with warm low-pass filter sweep."""
    rel_samples = int(0.85 * sr)
    total = note_samples + rel_samples
    vel_norm = velocity / 127.0

    # 4 detuned saw voices (2 left, 2 right)
    detunes = [-1.005, -1.0018, 1.0018, 1.005]
    phases = [0.0, 0.27, 0.54, 0.81]
    left = (
        osc_saw(freq * detunes[0], total, sr=sr, phase0=phases[0])
        + osc_saw(freq * detunes[1], total, sr=sr, phase0=phases[1])
    ) * 0.5
    right = (
        osc_saw(freq * detunes[2], total, sr=sr, phase0=phases[2])
        + osc_saw(freq * detunes[3], total, sr=sr, phase0=phases[3])
    ) * 0.5

    amp_env = adsr_envelope(total, note_samples, attack_s=0.28, decay_s=0.8, sustain_level=0.78, release_s=0.80, sr=sr)
    filt_env = adsr_envelope(total, note_samples, attack_s=0.45, decay_s=1.1, sustain_level=0.55, release_s=0.75, sr=sr)
    cutoff_curve = 450.0 + (1800.0 + 1600.0 * vel_norm) * filt_env

    left_f = time_varying_lowpass(left, cutoff_curve, resonance=0.22, sr=sr) * amp_env
    right_f = time_varying_lowpass(right, cutoff_curve, resonance=0.22, sr=sr) * amp_env

    gain = (0.30 + 0.70 * vel_norm) * 0.36
    stereo = np.empty((total, 2), dtype=np.float32)
    stereo[:, 0] = left_f * gain
    stereo[:, 1] = right_f * gain
    return stereo


def synth_strings(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Warm orchestral string section with slow bow attack, expressive vibrato, and body resonance."""
    rel_samples = int(0.75 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Delayed vibrato LFO
    vib_depth = 0.0035 * np.clip(t / 0.5, 0.0, 1.0)
    vib_l = 1.0 + vib_depth * np.sin(2.0 * np.pi * 5.3 * t)
    vib_r = 1.0 + vib_depth * np.sin(2.0 * np.pi * 5.5 * t + 1.1)

    phase_l = np.cumsum(freq * vib_l / sr) % 1.0
    phase_r = np.cumsum((freq * 1.003) * vib_r / sr) % 1.0

    saw_l = (2.0 * phase_l - 1.0).astype(np.float32)
    saw_r = (2.0 * phase_r - 1.0).astype(np.float32)

    amp_env = adsr_envelope(total, note_samples, attack_s=0.22, decay_s=0.5, sustain_level=0.82, release_s=0.70, sr=sr)
    cutoff = 1100.0 + 1800.0 * vel_norm
    left_f = lowpass_filter(saw_l, cutoff_hz=cutoff, q=0.85, sr=sr) * amp_env
    right_f = lowpass_filter(saw_r, cutoff_hz=cutoff, q=0.85, sr=sr) * amp_env

    gain = (0.35 + 0.65 * vel_norm) * 0.38
    stereo = np.empty((total, 2), dtype=np.float32)
    stereo[:, 0] = left_f * gain
    stereo[:, 1] = right_f * gain
    return stereo


def synth_polysynth(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Punchy polyphonic analog synth keys/arp (saw + pulse mix with snappy filter envelope)."""
    rel_samples = int(0.22 * sr)
    total = note_samples + rel_samples
    vel_norm = velocity / 127.0

    osc1 = osc_saw(freq * 0.9985, total, sr=sr)
    osc2 = osc_square(freq * 1.0015, total, duty=0.35, sr=sr)
    raw = 0.6 * osc1 + 0.4 * osc2

    amp_env = adsr_envelope(total, note_samples, attack_s=0.005, decay_s=0.28, sustain_level=0.45, release_s=0.20, sr=sr)
    filt_env = adsr_envelope(total, note_samples, attack_s=0.003, decay_s=0.18, sustain_level=0.22, release_s=0.18, sr=sr)
    cutoff_curve = 380.0 + (2800.0 + 2400.0 * vel_norm) * filt_env

    filtered = time_varying_lowpass(raw, cutoff_curve, resonance=0.35, sr=sr)
    mono = filtered * amp_env * (0.35 + 0.65 * vel_norm) * 0.48
    return pan_mono_to_stereo(mono, pan=pan)


def synth_lead(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Expressive synth lead with warm saturation, filter envelope, and singing vibrato."""
    rel_samples = int(0.25 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Vibrato kicks in gently after 0.15s
    vib = 1.0 + 0.004 * np.clip((t - 0.12) / 0.25, 0.0, 1.0) * np.sin(2.0 * np.pi * 5.8 * t)
    phase1 = np.cumsum((freq * vib) / sr) % 1.0
    phase2 = np.cumsum((freq * 1.003 * vib) / sr) % 1.0
    phase_sub = np.cumsum((freq * 0.5 * vib) / sr) % 1.0

    raw = (
        0.55 * (2.0 * phase1 - 1.0)
        + 0.35 * (2.0 * phase2 - 1.0)
        + 0.20 * np.sin(2.0 * np.pi * phase_sub)
    ).astype(np.float32)

    amp_env = adsr_envelope(total, note_samples, attack_s=0.012, decay_s=0.35, sustain_level=0.75, release_s=0.22, sr=sr)
    filt_env = adsr_envelope(total, note_samples, attack_s=0.015, decay_s=0.30, sustain_level=0.55, release_s=0.20, sr=sr)
    cutoff_curve = 700.0 + (3400.0 + 2200.0 * vel_norm) * filt_env

    filtered = time_varying_lowpass(raw, cutoff_curve, resonance=0.40, sr=sr)
    mono = np.tanh(filtered * 1.4).astype(np.float32) * amp_env * (0.4 + 0.6 * vel_norm) * 0.46
    return pan_mono_to_stereo(mono, pan=pan)


def synth_pluck_guitar(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Karplus-Strong physical string pluck model (warm acoustic/nylon guitar or harp)."""
    rel_samples = int(0.45 * sr)
    total = note_samples + rel_samples
    vel_norm = velocity / 127.0

    period = max(2, int(round(sr / max(30.0, freq))))
    rng = np.random.default_rng(int(freq * 73) % 100000)
    # Initial pluck burst filtered for warmth
    burst = rng.uniform(-1.0, 1.0, period).astype(np.float64)
    burst = lowpass_filter(burst.astype(np.float32), cutoff_hz=1200.0 + 3800.0 * vel_norm, sr=sr).astype(np.float64)
    burst -= np.mean(burst)

    # Precompute loop decay cycles vectorized
    n_cycles = (total // period) + 2
    damping = min(0.996, 0.986 + 0.008 * (1.0 - min(1.0, freq / 1200.0)))
    out = np.zeros(n_cycles * period, dtype=np.float64)
    curr = burst.copy()
    kernel = np.array([0.25, 0.50, 0.25], dtype=np.float64)

    for c in range(n_cycles):
        out[c * period : (c + 1) * period] = curr
        curr = np.convolve(np.pad(curr, (1, 1), mode="wrap"), kernel, mode="valid") * damping

    sig = out[:total].astype(np.float32)
    # Add warm body fundamental resonance
    t = np.arange(total, dtype=np.float32) / sr
    body = 0.22 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t * 4.5)
    amp_env = adsr_envelope(total, note_samples, attack_s=0.002, decay_s=0.9, sustain_level=0.18, release_s=0.38, sr=sr)

    mono = (sig + body) * amp_env * (0.35 + 0.65 * vel_norm) * 0.62
    return pan_mono_to_stereo(mono, pan=pan)


def synth_bell(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Crystalline FM vibraphone / bell chime (1 : 3.5 metallic ratio with warm fundamental)."""
    rel_samples = int(0.65 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    mod_env = np.exp(-t * 5.0) * (1.1 + 1.4 * vel_norm)
    mod = mod_env * np.sin(2.0 * np.pi * (freq * 3.5) * t)
    carrier = np.sin(2.0 * np.pi * freq * t + mod) + 0.3 * np.sin(2.0 * np.pi * (freq * 2.0) * t) * np.exp(-t * 4.0)

    amp_env = adsr_envelope(total, note_samples, attack_s=0.003, decay_s=1.2, sustain_level=0.12, release_s=0.60, sr=sr)
    mono = (carrier * amp_env * (0.3 + 0.7 * vel_norm) * 0.40).astype(np.float32)
    return pan_mono_to_stereo(mono, pan=pan)


def synth_bass(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Punchy analog synth bass (saw + square sub with snappy resonant low-pass filter)."""
    rel_samples = int(0.08 * sr)
    total = note_samples + rel_samples
    vel_norm = velocity / 127.0

    saw = osc_saw(freq, total, sr=sr)
    sq_sub = osc_square(freq * 0.5, total, duty=0.5, sr=sr)
    t = np.arange(total, dtype=np.float32) / sr
    sine_sub = np.sin(2.0 * np.pi * freq * t)
    raw = 0.55 * saw + 0.20 * sq_sub + 0.35 * sine_sub

    amp_env = adsr_envelope(total, note_samples, attack_s=0.003, decay_s=0.20, sustain_level=0.55, release_s=0.07, sr=sr)
    filt_env = adsr_envelope(total, note_samples, attack_s=0.002, decay_s=0.14, sustain_level=0.15, release_s=0.06, sr=sr)
    cutoff_curve = 140.0 + (1200.0 + 1400.0 * vel_norm) * filt_env

    filtered = time_varying_lowpass(raw, cutoff_curve, resonance=0.42, sr=sr)
    mono = np.tanh(filtered * 1.45).astype(np.float32) * amp_env * (0.45 + 0.55 * vel_norm) * 0.58
    return pan_mono_to_stereo(mono, pan=pan)


def synth_sub_bass(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Deep, clean sub bass with warm 2nd harmonic so it translates on laptop and phone speakers."""
    rel_samples = int(0.12 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    sig = np.sin(2.0 * np.pi * freq * t) + 0.28 * np.sin(2.0 * np.pi * (freq * 2.0) * t) + 0.08 * np.sin(2.0 * np.pi * (freq * 3.0) * t)
    amp_env = adsr_envelope(total, note_samples, attack_s=0.015, decay_s=0.3, sustain_level=0.75, release_s=0.10, sr=sr)
    mono = (np.tanh(sig * 1.2) * amp_env * (0.45 + 0.55 * vel_norm) * 0.56).astype(np.float32)
    return pan_mono_to_stereo(mono, pan=pan)


def synth_upright_bass(freq: float, note_samples: int, velocity: int, pan: float = 0.0, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Warm plucked acoustic upright bass for jazz, chillhop, and acoustic tracks."""
    rel_samples = int(0.15 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Slight pitch drop on finger pluck attack
    freq_env = freq * (1.0 + 0.025 * np.exp(-t * 45.0))
    phase = np.cumsum(freq_env / sr)
    sig = (
        1.0 * np.sin(2.0 * np.pi * phase)
        + 0.45 * np.sin(2.0 * np.pi * 2.0 * phase) * np.exp(-t * 4.0)
        + 0.22 * np.sin(2.0 * np.pi * 3.0 * phase) * np.exp(-t * 8.0)
        + 0.10 * np.sin(2.0 * np.pi * 4.0 * phase) * np.exp(-t * 14.0)
    )
    amp_env = adsr_envelope(total, note_samples, attack_s=0.006, decay_s=0.45, sustain_level=0.25, release_s=0.12, sr=sr)
    mono = lowpass_filter((sig * amp_env).astype(np.float32), cutoff_hz=650.0 + 450.0 * vel_norm, sr=sr)
    mono *= (0.45 + 0.55 * vel_norm) * 0.58
    return pan_mono_to_stereo(mono, pan=pan)


# ---------------------------------------------------------------------------
# Vocal Formant Synthesizer (Lead Vocal & Choir)
# ---------------------------------------------------------------------------

# Standard Vocal Formant Center Frequencies (F1, F2, F3 in Hz) and Bandwidths
VOWEL_FORMANTS: Dict[str, List[Tuple[float, float, float]]] = {
    "ah": [(730.0, 90.0, 1.0), (1090.0, 110.0, 0.55), (2440.0, 170.0, 0.25)],
    "eh": [(530.0, 80.0, 1.0), (1840.0, 120.0, 0.45), (2480.0, 170.0, 0.22)],
    "ee": [(270.0, 60.0, 1.0), (2290.0, 130.0, 0.35), (3010.0, 180.0, 0.18)],
    "oh": [(570.0, 80.0, 1.0), (840.0, 100.0, 0.48), (2410.0, 170.0, 0.20)],
    "oo": [(300.0, 65.0, 1.0), (870.0, 95.0, 0.40), (2240.0, 160.0, 0.16)],
}


def bandpass_formant_filter(audio: np.ndarray, center_hz: float, bw_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """2nd-order resonant bandpass filter modeling a vocal tract formant cavity."""
    nyq = 0.5 * sr
    c = float(np.clip(center_hz, 80.0, nyq * 0.90))
    q = max(1.0, c / max(20.0, bw_hz))
    w0 = 2.0 * math.pi * c / sr
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)

    b0 = alpha
    b1 = 0.0
    b2 = -alpha
    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha

    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, audio).astype(np.float32)


def synth_vocal_lead(
    freq: float,
    note_samples: int,
    velocity: int,
    pan: float = 0.0,
    sr: int = SAMPLE_RATE,
    vowel: str = "ah",
) -> np.ndarray:
    """
    Expressive Vocal Formant Synthesizer:
    - Rosenberg-style glottal pulse source with human pitch scoop & 5.6 Hz singing vibrato
    - Breath aspiration noise on consonant onset
    - 3 parallel resonant vocal tract formant filters (F1, F2, F3) for vowels ('ah', 'eh', 'ee', 'oh', 'oo')
    """
    rel_samples = int(0.28 * sr)
    total = note_samples + rel_samples
    t = np.arange(total, dtype=np.float64) / sr
    vel_norm = velocity / 127.0

    # Gentle human pitch scoop at note attack (starts 18 cents flat and glides to pitch in 45ms) + singing vibrato
    scoop = 1.0 - 0.010 * np.exp(-t * 42.0)
    vib_onset = np.clip((t - 0.14) / 0.25, 0.0, 1.0)
    vibrato = 1.0 + (0.0055 * vib_onset) * np.sin(2.0 * np.pi * 5.6 * t)
    f_curve = freq * scoop * vibrato

    phase1 = np.cumsum(f_curve / sr) % 1.0
    phase2 = np.cumsum((f_curve * 1.0018) / sr) % 1.0

    # Rich glottal waveform: band-limited saw + warm fundamental + 2nd harmonic
    glottal = (
        0.55 * (2.0 * phase1 - 1.0 - polyblep(phase1, freq / sr))
        + 0.30 * (2.0 * phase2 - 1.0 - polyblep(phase2, freq / sr))
        + 0.35 * np.sin(2.0 * np.pi * phase1)
    ).astype(np.float32)

    # Subtle breathiness
    rng = np.random.default_rng(int(freq * 131) % 100000)
    breath = rng.normal(0.0, 0.06, total).astype(np.float32) * (1.0 + 1.5 * np.exp(-t * 18.0)).astype(np.float32)
    source = glottal + breath

    v_key = (vowel or "ah").lower().strip()
    if v_key not in VOWEL_FORMANTS:
        # Cycle vowel deterministically by pitch if unspecified
        v_choices = ["ah", "oh", "eh", "ee", "oo"]
        v_key = v_choices[int(round(freq)) % len(v_choices)]

    formants = VOWEL_FORMANTS[v_key]
    vocal_tract = np.zeros(total, dtype=np.float32)
    for f_hz, bw_hz, gain_w in formants:
        vocal_tract += gain_w * bandpass_formant_filter(source, center_hz=f_hz, bw_hz=bw_hz, sr=sr)

    # Add fundamental chest resonance so low/mid vocal notes stay warm and full
    chest = 0.28 * np.sin(2.0 * np.pi * phase1).astype(np.float32)
    amp_env = adsr_envelope(total, note_samples, attack_s=0.035, decay_s=0.25, sustain_level=0.82, release_s=0.25, sr=sr)

    mono = np.tanh((vocal_tract * 2.2 + chest) * 1.25).astype(np.float32) * amp_env * (0.4 + 0.6 * vel_norm) * 0.52
    return pan_mono_to_stereo(mono, pan=pan)


def synth_vocal_choir(
    freq: float,
    note_samples: int,
    velocity: int,
    pan: float = 0.0,
    sr: int = SAMPLE_RATE,
    vowel: str = "ah",
) -> np.ndarray:
    """Lush multi-voice stereo choir ensemble blending 'ah' and 'oh' vowel formants."""
    v1 = synth_vocal_lead(freq * 0.998, note_samples, velocity, pan=max(-1.0, pan - 0.35), sr=sr, vowel=vowel or "ah")
    v2 = synth_vocal_lead(freq * 1.002, note_samples, velocity, pan=min(1.0, pan + 0.35), sr=sr, vowel="oh")
    return (0.65 * (v1 + v2)).astype(np.float32)


# ---------------------------------------------------------------------------
# Drum Kit Synthesizer
# ---------------------------------------------------------------------------

def synth_drum_hit(midi_pitch: int, velocity: int, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Synthesize an individual drum hit (Kick, Snare, Rim, Clap, Closed/Open Hat, Tom, Crash)."""
    vel_norm = velocity / 127.0
    rng = np.random.default_rng(midi_pitch * 997 + velocity)

    if midi_pitch == DRUM_KICK:
        dur = int(0.42 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        # Fast punchy pitch sweep: 155 Hz -> 48 Hz
        f_env = 47.0 + 115.0 * np.exp(-t * 36.0) + 180.0 * np.exp(-t * 220.0)
        phase = np.cumsum(f_env / sr)
        body = np.sin(2.0 * np.pi * phase) * np.exp(-t * 7.8)
        click = rng.normal(0.0, 0.25, dur) * np.exp(-t * 190.0)
        mono = np.tanh((body + click) * 1.5).astype(np.float32) * (0.5 + 0.5 * vel_norm) * 0.82
        return pan_mono_to_stereo(mono, pan=0.0)

    elif midi_pitch == DRUM_SNARE:
        dur = int(0.28 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        # Dual resonant drum head modes + crisp snare wires
        f1 = 185.0 + 90.0 * np.exp(-t * 55.0)
        body = (0.7 * np.sin(2.0 * np.pi * np.cumsum(f1 / sr)) + 0.35 * np.sin(2.0 * np.pi * 330.0 * t)) * np.exp(-t * 20.0)
        noise = rng.normal(0.0, 1.0, dur).astype(np.float32)
        noise = highpass_filter(noise, cutoff_hz=1100.0, sr=sr)
        noise = lowpass_filter(noise, cutoff_hz=8500.0, sr=sr)
        wires = noise * np.exp(-t * 13.5).astype(np.float32)
        mono = np.tanh((body.astype(np.float32) * 0.65 + wires * 0.75) * 1.3) * (0.4 + 0.6 * vel_norm) * 0.68
        return pan_mono_to_stereo(mono, pan=0.0)

    elif midi_pitch == DRUM_RIM:
        dur = int(0.09 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        rim = (
            np.sin(2.0 * np.pi * 480.0 * t) * np.exp(-t * 65.0)
            + 0.8 * np.sin(2.0 * np.pi * 1680.0 * t) * np.exp(-t * 110.0)
        )
        mono = np.tanh(rim * 1.6).astype(np.float32) * (0.35 + 0.65 * vel_norm) * 0.52
        return pan_mono_to_stereo(mono, pan=-0.1)

    elif midi_pitch == DRUM_CLAP:
        dur = int(0.24 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        noise = rng.normal(0.0, 1.0, dur).astype(np.float32)
        noise = highpass_filter(noise, cutoff_hz=950.0, sr=sr)
        noise = lowpass_filter(noise, cutoff_hz=5500.0, sr=sr)
        # Multi-burst clap envelope (3 micro-transients + tail)
        env = (
            np.exp(-((t - 0.000) ** 2) / 0.000015)
            + 0.85 * np.exp(-((t - 0.011) ** 2) / 0.000018)
            + 0.75 * np.exp(-((t - 0.022) ** 2) / 0.000025)
            + 0.55 * np.exp(-np.maximum(0.0, t - 0.022) * 17.0)
        )
        mono = (noise * env.astype(np.float32) * (0.35 + 0.65 * vel_norm) * 0.50).astype(np.float32)
        return pan_mono_to_stereo(mono, pan=0.12)

    elif midi_pitch in (DRUM_CLOSED_HAT, DRUM_OPEN_HAT, DRUM_RIDE):
        is_open = midi_pitch == DRUM_OPEN_HAT
        is_ride = midi_pitch == DRUM_RIDE
        dur_s = 0.36 if is_open else (0.48 if is_ride else 0.085)
        dur = int(dur_s * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        # Metallic 6-oscillator cymbal ratios + crisp high-passed noise
        cymbal_freqs = [263.0, 400.0, 521.0, 685.0, 845.0, 1110.0]
        metal = sum(np.sign(np.sin(2.0 * np.pi * (f * 6.2) * t)) for f in cymbal_freqs) / 6.0
        noise = rng.normal(0.0, 0.7, dur)
        raw = highpass_filter((0.45 * metal + 0.55 * noise).astype(np.float32), cutoff_hz=6200.0 if not is_ride else 4500.0, sr=sr)
        decay = 8.5 if is_open else (6.5 if is_ride else 48.0)
        env = np.exp(-t * decay).astype(np.float32)
        mono = raw * env * (0.3 + 0.7 * vel_norm) * 0.36
        return pan_mono_to_stereo(mono, pan=0.22 if is_open else -0.18)

    elif midi_pitch in (DRUM_LOW_TOM, DRUM_MID_TOM):
        base_f = 92.0 if midi_pitch == DRUM_LOW_TOM else 132.0
        dur = int(0.34 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        f_env = base_f + (base_f * 0.85) * np.exp(-t * 24.0)
        sig = np.sin(2.0 * np.pi * np.cumsum(f_env / sr)) * np.exp(-t * 9.5)
        mono = np.tanh(sig * 1.3).astype(np.float32) * (0.4 + 0.6 * vel_norm) * 0.65
        return pan_mono_to_stereo(mono, pan=-0.25 if midi_pitch == DRUM_LOW_TOM else 0.25)

    else:  # DRUM_CRASH
        dur = int(1.4 * sr)
        t = np.arange(dur, dtype=np.float64) / sr
        noise = rng.normal(0.0, 1.0, dur).astype(np.float32)
        raw = highpass_filter(noise, cutoff_hz=3800.0, sr=sr)
        env = np.exp(-t * 2.6).astype(np.float32)
        mono = raw * env * (0.3 + 0.7 * vel_norm) * 0.34
        return pan_mono_to_stereo(mono, pan=0.3)


# ---------------------------------------------------------------------------
# Studio Effects (Chorus, Delay, Reverb, Sidechain, Mastering)
# ---------------------------------------------------------------------------

def apply_stereo_chorus(stereo: np.ndarray, depth_ms: float = 2.8, rate_hz: float = 0.65, mix: float = 0.30, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Rich stereo chorus using modulated fractional delay lines."""
    if mix <= 0.01 or len(stereo) == 0:
        return stereo
    n = len(stereo)
    t = np.arange(n, dtype=np.float64) / sr
    base_delay = 0.012 * sr
    mod_samples = (depth_ms * 0.001) * sr

    idx = np.arange(n, dtype=np.float64)
    delay_l = base_delay + mod_samples * np.sin(2.0 * np.pi * rate_hz * t)
    delay_r = base_delay + mod_samples * np.cos(2.0 * np.pi * rate_hz * t)

    read_l = np.clip(idx - delay_l, 0, n - 1)
    read_r = np.clip(idx - delay_r, 0, n - 1)

    i_l = read_l.astype(np.int32)
    f_l = (read_l - i_l).astype(np.float32)
    i_l_next = np.minimum(i_l + 1, n - 1)
    wet_l = (1.0 - f_l) * stereo[i_l, 0] + f_l * stereo[i_l_next, 0]

    i_r = read_r.astype(np.int32)
    f_r = (read_r - i_r).astype(np.float32)
    i_r_next = np.minimum(i_r + 1, n - 1)
    wet_r = (1.0 - f_r) * stereo[i_r, 1] + f_r * stereo[i_r_next, 1]

    out = np.empty_like(stereo)
    out[:, 0] = (1.0 - mix) * stereo[:, 0] + mix * wet_l
    out[:, 1] = (1.0 - mix) * stereo[:, 1] + mix * wet_r
    return out


def apply_ping_pong_delay(
    stereo: np.ndarray,
    bpm: float = 120.0,
    delay_beats: float = 0.75,
    feedback: float = 0.36,
    mix: float = 0.22,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Tempo-synced stereo ping-pong delay (default dotted 8th note = 0.75 beats)."""
    if mix <= 0.01 or len(stereo) == 0:
        return stereo
    delay_sec = (60.0 / max(40.0, bpm)) * delay_beats
    d_samples = max(1, int(round(delay_sec * sr)))
    n = len(stereo)

    wet_l = np.zeros(n, dtype=np.float32)
    wet_r = np.zeros(n, dtype=np.float32)
    # Filtered mono feed for clean non-muddy repeats
    mono_src = highpass_filter(0.5 * (stereo[:, 0] + stereo[:, 1]), cutoff_hz=280.0, sr=sr)
    mono_src = lowpass_filter(mono_src, cutoff_hz=3600.0, sr=sr)

    gain = 1.0
    for tap in range(1, 7):
        offset = tap * d_samples
        if offset >= n:
            break
        if tap % 2 == 1:
            wet_l[offset:] += mono_src[:-offset] * gain
        else:
            wet_r[offset:] += mono_src[:-offset] * gain
        gain *= feedback

    out = stereo.copy()
    out[:, 0] += mix * wet_l
    out[:, 1] += mix * wet_r
    return out


def apply_stereo_reverb(
    stereo: np.ndarray,
    room_size: float = 0.75,
    damping: float = 0.35,
    mix: float = 0.25,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """
    Fast, lush stereo algorithmic reverb using a velvet-noise early-reflection + exponentially
    damped late-diffuse stereo impulse response convolved via FFT (`scipy.signal.fftconvolve`).
    """
    if mix <= 0.01 or len(stereo) == 0:
        return stereo

    rt60 = 0.6 + 2.4 * float(np.clip(room_size, 0.1, 1.0))
    ir_len = int(rt60 * sr)
    t = np.arange(ir_len, dtype=np.float32) / sr

    rng = np.random.default_rng(2026)
    # Early reflections + late exponential diffuse tail
    env = np.exp(-t * (4.2 / rt60)).astype(np.float32)
    # Pre-delay fade-in (15 ms) so dry transients stay crisp
    predelay = int(0.015 * sr)
    env[:predelay] *= np.linspace(0.0, 1.0, predelay, dtype=np.float32)

    ir_l = rng.normal(0.0, 1.0, ir_len).astype(np.float32) * env
    ir_r = rng.normal(0.0, 1.0, ir_len).astype(np.float32) * env

    cutoff = 6500.0 - 4200.0 * float(np.clip(damping, 0.0, 0.9))
    ir_l = lowpass_filter(highpass_filter(ir_l, 160.0, sr=sr), cutoff, sr=sr)
    ir_r = lowpass_filter(highpass_filter(ir_r, 160.0, sr=sr), cutoff, sr=sr)

    # Normalize IR energy
    norm = math.sqrt(float(np.sum(ir_l ** 2)) + 1e-8)
    ir_l /= norm
    ir_r /= norm

    n = len(stereo)
    wet_l = signal.fftconvolve(stereo[:, 0], ir_l, mode="full")[:n].astype(np.float32)
    wet_r = signal.fftconvolve(stereo[:, 1], ir_r, mode="full")[:n].astype(np.float32)

    out = np.empty_like(stereo)
    out[:, 0] = (1.0 - mix * 0.35) * stereo[:, 0] + mix * wet_l
    out[:, 1] = (1.0 - mix * 0.35) * stereo[:, 1] + mix * wet_r
    return out


def compute_sidechain_envelope(
    kick_times_sec: List[float],
    total_samples: int,
    duck_amount: float = 0.55,
    release_sec: float = 0.24,
    sr: int = SAMPLE_RATE,
) -> np.ndarray:
    """Build a smooth sidechain gain ducking curve triggered by kick drum onsets."""
    env = np.ones(total_samples, dtype=np.float32)
    if duck_amount <= 0.01 or not kick_times_sec:
        return env

    duck_len = int(release_sec * sr)
    attack_len = max(1, int(0.005 * sr))
    t_rel = np.linspace(0.0, 1.0, duck_len - attack_len, dtype=np.float32)
    duck_shape = np.ones(duck_len, dtype=np.float32)
    duck_shape[:attack_len] = np.linspace(1.0, 1.0 - duck_amount, attack_len, dtype=np.float32)
    duck_shape[attack_len:] = (1.0 - duck_amount) + duck_amount * (t_rel ** 1.6)

    for kt in kick_times_sec:
        start = int(round(kt * sr))
        if 0 <= start < total_samples:
            end = min(total_samples, start + duck_len)
            seg_len = end - start
            env[start:end] = np.minimum(env[start:end], duck_shape[:seg_len])

    return env


def master_bus_processor(stereo: np.ndarray, target_peak_db: float = -0.8, sr: int = SAMPLE_RATE) -> np.ndarray:
    """
    Studio mastering chain:
    1. 25 Hz sub-sonic DC / rumble high-pass filter
    2. Gentle stereo bus glue & harmonic warmth
    3. Clean peak normalization to `target_peak_db` (default -0.8 dBFS, zero clipping)
    """
    if len(stereo) == 0:
        return stereo

    out = np.empty_like(stereo)
    out[:, 0] = highpass_filter(stereo[:, 0], cutoff_hz=25.0, sr=sr)
    out[:, 1] = highpass_filter(stereo[:, 1], cutoff_hz=25.0, sr=sr)

    # Pre-scale to comfortable RMS before soft-knee saturation
    curr_peak = float(np.max(np.abs(out)))
    if curr_peak > 1e-6:
        out = out / curr_peak

    # Gentle soft-knee bus compression / tape warmth
    out = np.tanh(out * 1.25).astype(np.float32)

    target_lin = 10.0 ** (target_peak_db / 20.0)
    final_peak = float(np.max(np.abs(out)))
    if final_peak > 1e-6:
        out *= float(target_lin / final_peak)

    return out


# ---------------------------------------------------------------------------
# Multi-Track Renderer
# ---------------------------------------------------------------------------

INSTRUMENT_DISPATCH = {
    "epiano": synth_epiano,
    "rhodes": synth_epiano,
    "piano": synth_piano,
    "analog_pad": synth_analog_pad,
    "pad": synth_analog_pad,
    "strings": synth_strings,
    "polysynth": synth_polysynth,
    "arp": synth_polysynth,
    "lead_synth": synth_lead,
    "lead": synth_lead,
    "pluck_guitar": synth_pluck_guitar,
    "guitar": synth_pluck_guitar,
    "harp": synth_pluck_guitar,
    "bell": synth_bell,
    "synth_bass": synth_bass,
    "bass": synth_bass,
    "sub_bass": synth_sub_bass,
    "upright_bass": synth_upright_bass,
    "vocal_lead": synth_vocal_lead,
    "vocal": synth_vocal_lead,
    "vocals": synth_vocal_lead,
    "vocal_choir": synth_vocal_choir,
    "choir": synth_vocal_choir,
}


def render_composition(
    notes: List[NoteEvent],
    track_configs: Dict[str, Dict],
    bpm: float = 120.0,
    total_beats: Optional[float] = None,
    tail_seconds: float = 2.0,
    sr: int = SAMPLE_RATE,
) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """
    Render a list of `NoteEvent` objects across multiple configured tracks into a mastered
    stereo audio array `(N, 2)` and a dictionary of per-track stereo stems.
    """
    sec_per_beat = 60.0 / max(30.0, float(bpm))
    if total_beats is None:
        total_beats = max((n.end_beat for n in notes), default=16.0)

    total_sec = total_beats * sec_per_beat + tail_seconds
    total_samples = int(math.ceil(total_sec * sr))

    # Group notes by track
    by_track: Dict[str, List[NoteEvent]] = {}
    kick_times_sec: List[float] = []

    for n in notes:
        by_track.setdefault(n.track, []).append(n)
        if (n.channel == 9 or track_configs.get(n.track, {}).get("instrument") == "drums") and n.pitch == DRUM_KICK:
            kick_times_sec.append(n.start_beat * sec_per_beat)

    stems: Dict[str, np.ndarray] = {}
    master = np.zeros((total_samples, 2), dtype=np.float32)

    for track_name, track_notes in by_track.items():
        cfg = track_configs.get(track_name, {})
        inst_name = cfg.get("instrument", "polysynth").lower()
        gain = float(cfg.get("gain", 0.8))
        pan = float(cfg.get("pan", 0.0))
        chorus_mix = float(cfg.get("chorus", 0.0))
        delay_mix = float(cfg.get("delay", 0.0))
        reverb_mix = float(cfg.get("reverb", 0.18))
        sidechain = float(cfg.get("sidechain", 0.0))

        stem = np.zeros((total_samples, 2), dtype=np.float32)
        is_drums = (inst_name == "drums")

        synth_fn = INSTRUMENT_DISPATCH.get(inst_name, synth_polysynth)

        for ev in track_notes:
            start_idx = int(round(ev.start_beat * sec_per_beat * sr))
            if start_idx >= total_samples or start_idx < 0:
                continue
            note_samples = max(1, int(round(ev.duration_beats * sec_per_beat * sr)))

            if is_drums or ev.channel == 9:
                audio_clip = synth_drum_hit(ev.pitch, ev.velocity, sr=sr)
            else:
                freq = midi_to_freq(ev.pitch)
                ev_pan = ev.pan if ev.pan != 0.0 else pan
                if synth_fn in (synth_vocal_lead, synth_vocal_choir) and ev.lyric:
                    audio_clip = synth_fn(freq, note_samples, ev.velocity, pan=ev_pan, sr=sr, vowel=ev.lyric)
                else:
                    audio_clip = synth_fn(freq, note_samples, ev.velocity, pan=ev_pan, sr=sr)

            end_idx = min(total_samples, start_idx + len(audio_clip))
            clip_len = end_idx - start_idx
            if clip_len > 0:
                stem[start_idx:end_idx] += audio_clip[:clip_len]

        # Per-track effects chain
        if chorus_mix > 0.01:
            stem = apply_stereo_chorus(stem, mix=chorus_mix, sr=sr)
        if delay_mix > 0.01:
            stem = apply_ping_pong_delay(stem, bpm=bpm, mix=delay_mix, sr=sr)
        if reverb_mix > 0.01:
            stem = apply_stereo_reverb(stem, room_size=float(cfg.get("room_size", 0.72)), mix=reverb_mix, sr=sr)
        if sidechain > 0.01 and kick_times_sec:
            sc_env = compute_sidechain_envelope(kick_times_sec, total_samples, duck_amount=sidechain, sr=sr)
            stem[:, 0] *= sc_env
            stem[:, 1] *= sc_env

        stem *= gain
        stems[track_name] = stem
        master += stem

    master = master_bus_processor(master, target_peak_db=-0.8, sr=sr)
    return master, stems
