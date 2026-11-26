# Declarative Score JSON Reference

The `compose_cli.py` compiler accepts a JSON specification that defines the key, scale, tempo, instrument mix, and multi-section arrangement.

## Top-Level Schema

```json
{
  "title": "Midnight Drive",
  "genre": "Synthwave",
  "key": "D",
  "scale": "natural_minor",
  "bpm": 116,
  "swing": 0.0,
  "humanize_timing": 0.004,
  "humanize_velocity": 4,
  "seed": 42,
  "tracks": {
    "pad": {
      "instrument": "analog_pad",
      "gain": 0.72,
      "pan": 0.0,
      "chorus": 0.35,
      "reverb": 0.35,
      "sidechain": 0.50
    },
    "bass": {
      "instrument": "synth_bass",
      "gain": 0.88,
      "pan": 0.0,
      "sidechain": 0.55
    },
    "lead": {
      "instrument": "lead_synth",
      "gain": 0.82,
      "pan": 0.1,
      "delay": 0.28,
      "reverb": 0.25
    },
    "drums": {
      "instrument": "drums",
      "gain": 0.95
    }
  },
  "sections": [ ... ]
}
```

## Supported Scales (`scale`)

- `major` / `ionian`
- `natural_minor` / `minor` / `aeolian`
- `harmonic_minor`
- `melodic_minor`
- `dorian`
- `phrygian`
- `lydian`
- `mixolydian`
- `pentatonic_major`
- `pentatonic_minor`
- `blues`

## Supported Chord Symbols (`chords`)

Chords can be written either as absolute chord names (`"Dm9"`, `"Bbmaj7"`, `"G7alt"`, `"Cm7/Bb"`) or Roman numerals (`"i7"`, `"VI"`, `"ii9"`, `"V13"`, `"Imaj9"`):
- Triads & Suspensions: `""` (major), `"m"`, `"dim"`, `"aug"`, `"sus2"`, `"sus4"`, `"5"`
- 6th & 7th Chords: `"6"`, `"m6"`, `"7"`, `"maj7"`, `"m7"`, `"mMaj7"`, `"dim7"`, `"m7b5"`, `"7sus4"`
- Extended & Altered Chords: `"add9"`, `"madd9"`, `"9"`, `"maj9"`, `"m9"`, `"11"`, `"m11"`, `"13"`, `"7b9"`, `"7#9"`, `"7alt"`

The voice-leading solver automatically chooses inversions and spacings that minimize jumps between chords and avoid parallel fifths and octaves.

## Section Layers (`sections[].layers`)

Each section in `"sections"` defines a chord progression and any combination of the following layers:

1. **`chords_track`**:
   - `"track"`: target track name
   - `"rhythm"`: `"sustained"` (full chord duration), `"stabs_8th"` (rhythmic 8th-note chord stabs), or `"lofi_comp"` (laid-back syncopated Rhodes comping with rolled chord attacks)
2. **`arp`**:
   - `"track"`: target track name
   - `"pattern"`: `"up"`, `"down"`, `"up_down"`, `"alberti"`, or `"pinky_thumb"`
   - `"step_beats"`: `0.25` (16th notes) or `0.5` (8th notes)
   - `"octave_span"`: `1`, `2`, or `3`
3. **`bass`**:
   - `"track"`: target track name
   - `"style"`: `"driving_16th"`, `"walking_jazz"`, `"boom_bap"`, `"baroque_continuo"`, or `"sub_drone"`
   - `"octave"`: typically `2`
4. **`melody` and `counter_melody`**:
   - `"track"`: target track name
   - `"octave"`: base octave (e.g., `5`)
   - `"degrees"`: list of `[scale_degree, start_beat_in_section, duration_beats, velocity]` tuples (where degree `1` is the tonic, `5` is the fifth, `8` is the octave tonic).
   - Or `"notes"`: list of `{"pitch": "A5", "start": 0.0, "duration": 1.5, "velocity": 102}` objects.
5. **`drums`**:
   - `"track"`: `"drums"`
   - `"style"`: `"synthwave"`, `"lofi_chillhop"`, or `"euclidean_idm"`
   - `"mode"`: `"full"`, `"kick_and_hats"`, or `"hats_and_rim"`
