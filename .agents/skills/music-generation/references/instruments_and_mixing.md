# Instruments, Arrangement, and Studio Mixing Guide

## Register Separation Best Practices

To create clear, professional mixes that never sound muddy:

| Role | Recommended Instruments | MIDI Pitch Range | Panning | Effects & Mixing |
| :--- | :--- | :--- | :--- | :--- |
| **Sub / Bass** | `synth_bass`, `upright_bass`, `sub_bass` | `32` – `52` (G#1 – E3) | `0.0` (Center) | Low reverb (`0.0`–`0.06`), sidechain (`0.35`–`0.55`) |
| **Warm Pads / Strings** | `analog_pad`, `strings` | `48` – `74` (C3 – D5) | `0.0` (Wide Stereo) | Chorus (`0.25`), Reverb (`0.32`), Sidechain (`0.40`) |
| **Keys / Chords** | `epiano`, `piano`, `polysynth` | `50` – `76` (D3 – E5) | `-0.15` to `+0.15` | Chorus (`0.15`), Reverb (`0.22`) |
| **Arpeggios / Plucks** | `pluck_guitar`, `polysynth`, `bell` | `57` – `84` (A3 – C6) | `-0.25` to `+0.25` | Ping-Pong Delay (`0.22`), Reverb (`0.24`) |
| **Lead Melody** | `lead_synth`, `piano`, `pluck_guitar`, `bell` | `60` – `86` (C4 – D6) | `-0.08` to `+0.08` | Delay (`0.24`), Reverb (`0.26`) |
| **Drums & Percussion** | `drums` | GM Map (`36`–`51`) | Kit Auto-Panned | Tight room reverb (`0.10`–`0.16`) |

## General MIDI Drum Pitch Map (`drums` instrument)

- `36`: Kick Drum (Punchy pitch-enveloped sub kick)
- `37`: Rimshot (Crisp wooden cross-stick)
- `38`: Snare Drum (Dual-mode body + filtered snare wires)
- `39`: Hand Clap (Multi-burst stereo clap)
- `42`: Closed Hi-Hat
- `45`: Low Tom
- `46`: Open Hi-Hat
- `47`: Mid Tom
- `49`: Crash Cymbal
- `51`: Ride Cymbal
