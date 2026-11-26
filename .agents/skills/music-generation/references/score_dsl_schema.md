# Declarative Score DSL Schema (`score.json`)

The `compose_cli.py` compiler accepts a human-readable JSON file describing the song's key, tempo, tracks, and section-by-section arrangement.

## Top-Level Fields

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `title` | `string` | `"Untitled"` | Display title of the composition |
| `key` | `string` | `"C"` | Root pitch class (`C`, `C#`, `D`, `Eb`, `E`, `F`, `F#`, `G`, `Ab`, `A`, `Bb`, `B`) |
| `scale` | `string` | `"minor"` | Scale/mode (`major`, `minor`, `harmonic_minor`, `dorian`, `mixolydian`, `lydian`, `pentatonic_minor`, `blues`) |
| `bpm` | `number` | `120.0` | Tempo in beats per minute (quarter notes) |
| `swing` | `number` | `0.0` | 16th-note swing (`0.0` = straight, `0.15` = light groove, `0.25` = lazy boom-bap swing) |
| `seed` | `integer` | `42` | Random seed for deterministic humanization and generative fills |
| `lead_track` | `string` | `null` | Name of the primary melody track for ABC lead sheet export |
| `tracks` | `object` | `{}` | Dictionary configuring each instrument track and its effects |
| `sections` | `array` | `[]` | Ordered list of musical sections (`Intro`, `Verse`, `Chorus`, etc.) |

---

## Track Configuration (`tracks.<track_name>`)

```json
"tracks": {
  "keys": {
    "instrument": "epiano",
    "gain": 0.75,
    "pan": -0.1,
    "chorus": 0.25,
    "delay": 0.15,
    "reverb": 0.28,
    "sidechain": 0.25
  }
}
```

- **`instrument`**: One of `piano`, `epiano`, `rhodes`, `analog_pad`, `pad`, `strings`, `polysynth`, `arp`, `lead_synth`, `lead`, `pluck_guitar`, `guitar`, `harp`, `bell`, `synth_bass`, `sub_bass`, `upright_bass`, `drums`.
- **`gain`**: Linear track volume multiplier (`0.0` to `1.2`, typical `0.55` – `0.88`).
- **`pan`**: Stereo balance (`-1.0` full left, `0.0` center, `+1.0` full right). Keep kick and bass centered (`0.0`).
- **`chorus`**: Stereo chorus wet mix (`0.0` to `0.6`).
- **`delay`**: Tempo-synced dotted-8th ping-pong delay wet mix (`0.0` to `0.5`).
- **`reverb`**: Convolution stereo reverb wet mix (`0.0` to `0.6`).
- **`sidechain`**: Kick-triggered ducking depth (`0.0` to `0.75`). Great on pads and bass (`0.35` – `0.55`).

---

## Section Specification (`sections[]`)

Each section defines its length in 4/4 `bars`, its harmonic progression `chords` (either Roman numerals like `["i7", "VI", "III", "VII"]` or explicit chords like `["Dm9", "G13", "Cmaj9", "A7alt"]`), and an `arrangement` object mapping active tracks to their pattern generators.

### Arrangement Modes (`sections[].arrangement.<track_name>`)

1. **`"mode": "chords"`** — Voice-led harmonic accompaniment:
   - `"velocity"`: Base MIDI velocity (`40`–`120`)
   - `"strum_beats"`: Optional rhythmic comping subdivision (e.g. `1.0` or `0.5`); omit for sustained pads
   - `"strum_spread"`: Optional arpeggiated roll across chord tones in beats (e.g. `0.06` for acoustic guitar/harp strums)
   - `"gate"`: Note length ratio (`0.5` staccato to `0.98` legato)

2. **`"mode": "notes"`** — Explicit composed melody, riff, hook, or counterpoint:
   - `"octave"`: Base octave (`4` = middle octave C4)
   - `"loop_beats"`: Length of the phrase loop in beats (e.g. `8.0` or `16.0`); repeats to fill the section
   - `"notes"`: Array of `[pitch, start_beat, duration_beats, velocity]` tuples.
     - `pitch` can be a scientific note name (`"D5"`, `"F4"`, `"A4"`), a scale-degree string (`"d1"`, `"d3"`, `"d5"`, `"d8"`), or a MIDI integer (`62`).

3. **`"mode": "arp"`** — Chord-tracking arpeggiator:
   - `"pattern"`: `"up"`, `"down"`, `"up_down"`, `"alberti"`, `"pinky_thumb"`
   - `"step_beats"`: `0.25` (16th notes) or `0.5` (8th notes)
   - `"octave_span"`: `1`, `2`, or `3`

4. **`"mode": "bass"`** — Harmonic bassline generator:
   - `"style"`: `"driving_16th"`, `"walking_jazz"`, `"boom_bap"`, `"baroque_continuo"`, `"sub_drone"`
   - `"octave"`: `2` (standard bass register)

5. **`"mode": "drums"`** — Drum groove generator:
   - `"style"`: `"synthwave"`, `"lofi_chillhop"`, `"euclidean_idm"`
   - `"only_pitches"`: Optional array of GM drum pitches (e.g. `[36, 42]` for kick + closed hat only during an intro)
   - `"exclude_pitches"`: Optional array of GM drum pitches to mute in a breakdown
