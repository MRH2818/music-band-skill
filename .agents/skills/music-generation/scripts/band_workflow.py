"""
Antigravity `run_workflow` Multi-Agent Band & Conductor Session (`band_workflow.py`).

Orchestrates 5 distinct Band Member LLM Agents + 1 Conductor LLM Agent:
- Keyboardist Agent: Establishes the 8-bar chord progression (32 beats) in A Natural Minor (112 BPM)
- Drummer Agent: Listens to the Keyboardist's chord structure and sets the groove & kick accents
- Bassist Agent: Listens to the Keyboardist's chords and Drummer's groove to lock the bassline
- Lead Vocalist Agent: Listens to the rhythm & harmony section to compose a vocal formant melody
  with vowel articulations ('ah', 'oh', 'eh', 'ee', 'oo') and breathing space
- Lead Guitarist Agent: Listens to the Lead Vocalist's note timings and plays call-and-response
  guitar licks in the vocal breathing gaps
- Conductor Agent: Auditions Take 1, reviews the acoustic & harmonic synergy metrics from
  `band_agents.py`, and gives targeted feedback to each agent for Take 2!
"""

import json
import shutil
import subprocess
from pathlib import Path

WORKSPACE_ROOT = Path(WORKSPACES[0]) if WORKSPACES else Path.cwd()
SCRIPTS_DIR = WORKSPACE_ROOT / ".agents" / "skills" / "music-generation" / "scripts"
OUT_DIR = WORKSPACE_ROOT / "examples" / "06_after_hours_agent_band"
OUT_DIR.mkdir(parents=True, exist_ok=True)

phase("1. Rhythm & Harmony Section (Keyboardist + Drummer)")

keys_agent = agent(
    "You are the Keyboardist Agent in a 5-piece studio band playing 'After Hours Ensemble' "
    "in A Natural Minor at 112 BPM (4/4 time, 4 beats per chord). "
    "You play Rhodes electric piano (`epiano`). Choose smooth, soulful 7th/9th chords in A minor.",
    role="Keyboardist Agent (Rhodes)",
    model="flash",
)

keys_part = await keys_agent(
    "Propose an 8-bar chord progression (8 chord symbols, 4 beats each = 32 beats total) "
    "in A Natural Minor (e.g. using chords like Am9, Fmaj7, Dm9, Em7, G6, E7alt) and explain "
    "your voicing strategy for the band.",
    schema={
        "type": "object",
        "properties": {
            "chords": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Exactly 8 chord symbols for an 8-bar section (4 beats each)",
            },
            "rhythm_style": {
                "type": "string",
                "enum": ["lofi_comp", "sustained", "stabs_8th"],
            },
            "notes_to_band": {"type": "string"},
        },
        "required": ["chords", "rhythm_style", "notes_to_band"],
    },
)
chords_list = (keys_part.get("chords") or ["Am9", "Fmaj7", "Dm9", "E7alt", "Am9", "G6", "Fmaj7", "E7alt"])[:8]
while len(chords_list) < 8:
    chords_list.append("Am9")
log(f"Keyboardist Agent laid down chords: {chords_list} ({keys_part.get('notes_to_band')})")

drummer_agent = agent(
    "You are the Drummer Agent in a 5-piece studio band. You listen closely to the Keyboardist "
    "and provide a pocket groove for the Bassist and Vocalist.",
    role="Drummer Agent (Kit)",
    model="flash",
)

drum_part = await drummer_agent(
    f"The Keyboardist is playing these 8 bars in A Minor at 112 BPM: {chords_list} "
    f"with style '{keys_part.get('rhythm_style')}'. Their note to the band: '{keys_part.get('notes_to_band')}'. "
    "Choose your drum groove style ('synthwave' for punchy 4-on-the-floor/backbeat or 'lofi_chillhop' for laid-back pocket) "
    "and describe where your kick drum transients fall so the Bassist can lock in.",
    schema={
        "type": "object",
        "properties": {
            "drum_style": {"type": "string", "enum": ["synthwave", "lofi_chillhop"]},
            "kick_pocket_description": {"type": "string"},
        },
        "required": ["drum_style", "kick_pocket_description"],
    },
)
log(f"Drummer Agent groove: {drum_part.get('drum_style')} — {drum_part.get('kick_pocket_description')}")

phase("2. Bassist & Lead Vocalist Listen to Rhythm Section")

bass_agent = agent(
    "You are the Bassist Agent in a 5-piece studio band. You listen to both the Drummer's kick "
    "transients and the Keyboardist's chord roots/extensions.",
    role="Bassist Agent (Synth/Upright)",
    model="flash",
)

vocal_agent = agent(
    "You are the Lead Vocalist Agent in a 5-piece studio band. You sing expressive 12-TET vocal "
    "melodies synthesized with vowel formants ('ah', 'oh', 'eh', 'ee', 'oo'). "
    "You listen to the Keyboardist's chords and leave 1-to-2 beat breathing gaps at the end of every 2-bar phrase (around beats 6-8, 14-16, 22-24, 30-32) so the Lead Guitarist can play call-and-response fills.",
    role="Lead Vocalist Agent (Formant Vocals)",
    model="flash",
)

bass_part, vocal_part = await parallel(
    [
        ("bass", bass_agent),
        ("vocal", vocal_agent),
    ],
    lambda item: (
        item[1](
            f"Keyboardist chords (4 beats each, 32 beats total): {chords_list}. "
            f"Drummer groove: {drum_part.get('drum_style')} ({drum_part.get('kick_pocket_description')}). "
            "Choose your bass instrument ('synth_bass' or 'upright_bass') and bassline style ('driving_16th', 'walking_jazz', or 'boom_bap'), "
            "and explain how you lock to the Drummer's kick.",
            schema={
                "type": "object",
                "properties": {
                    "instrument": {"type": "string", "enum": ["synth_bass", "upright_bass"]},
                    "bass_style": {"type": "string", "enum": ["driving_16th", "walking_jazz", "boom_bap"]},
                    "listening_note": {"type": "string"},
                },
                "required": ["instrument", "bass_style", "listening_note"],
            },
        )
        if item[0] == "bass"
        else item[1](
            f"Keyboardist chords across 32 beats (4 beats per chord): {chords_list}. "
            f"Drummer groove: {drum_part.get('drum_style')}. "
            "Compose a catchy 12-to-16 note vocal melody across beats 0.0 to 30.0 in A Natural Minor using scale degrees (1=A, 2=B, 3=C, 4=D, 5=E, 6=F, 7=G, 8=High A). "
            "Leave clear breathing gaps around beats 6.0-8.0, 14.0-16.0, 22.0-24.0, and 30.0-32.0 for the Lead Guitarist!",
            schema={
                "type": "object",
                "properties": {
                    "notes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "degree": {"type": "integer"},
                                "start_beat": {"type": "number"},
                                "duration_beats": {"type": "number"},
                                "velocity": {"type": "integer"},
                                "vowel": {"type": "string", "enum": ["ah", "oh", "eh", "ee", "oo"]},
                            },
                            "required": ["degree", "start_beat", "duration_beats", "velocity", "vowel"],
                        },
                    },
                    "listening_note": {"type": "string"},
                },
                "required": ["notes", "listening_note"],
            },
        )
    ),
)

log(f"Bassist Agent: {bass_part.get('instrument')} / {bass_part.get('bass_style')} — {bass_part.get('listening_note')}")
log(f"Vocalist Agent composed {len(vocal_part.get('notes', []))} vocal formant notes — {vocal_part.get('listening_note')}")

phase("3. Lead Guitarist Listens to Vocalist for Call-and-Response")

guitar_agent = agent(
    "You are the Lead Guitarist Agent (`pluck_guitar`). You listen directly to the Lead Vocalist's "
    "note timings and play tasteful call-and-response counter-melody licks in the gaps where the Vocalist is resting.",
    role="Lead Guitarist Agent (Call & Response)",
    model="flash",
)

guitar_part = await guitar_agent(
    f"The Keyboardist's chords (32 beats): {chords_list}. "
    f"The Lead Vocalist is singing these notes: {json.dumps(vocal_part.get('notes', []))}. "
    "Compose 8 to 12 call-and-response guitar notes in A Natural Minor (scale degrees 1..10) that primarily fill the Vocalist's breathing gaps (around beats 6-8, 14-16, 22-24, 28-32) without stepping on the vocal phrases.",
    schema={
        "type": "object",
        "properties": {
            "notes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "degree": {"type": "integer"},
                        "start_beat": {"type": "number"},
                        "duration_beats": {"type": "number"},
                        "velocity": {"type": "integer"},
                    },
                    "required": ["degree", "start_beat", "duration_beats", "velocity"],
                },
            },
            "listening_note": {"type": "string"},
        },
        "required": ["notes", "listening_note"],
    },
)
log(f"Lead Guitarist Agent composed {len(guitar_part.get('notes', []))} call-and-response notes — {guitar_part.get('listening_note')}")

phase("4. Conductor Agent Auditions Take 1 & Gives Feedback to All Band Agents")

conductor_agent = agent(
    "You are the Band Conductor Agent. You listen to all 5 band members (Keyboardist, Drummer, Bassist, "
    "Lead Vocalist, Lead Guitarist), evaluate their rhythmic pocket, harmonic consonance, and vocal/guitar "
    "call-and-response interplay, and give specific, actionable feedback to every member for Take 2.",
    role="Conductor Agent",
    model="flash",
)

conductor_review = await conductor_agent(
    f"Audition Take 1 of 'After Hours Ensemble' (A Natural Minor, 112 BPM):\n"
    f"- Keyboardist (Rhodes): chords={chords_list}, style={keys_part.get('rhythm_style')}\n"
    f"- Drummer: style={drum_part.get('drum_style')}, pocket={drum_part.get('kick_pocket_description')}\n"
    f"- Bassist: instrument={bass_part.get('instrument')}, style={bass_part.get('bass_style')}\n"
    f"- Lead Vocalist notes: {json.dumps(vocal_part.get('notes', []))}\n"
    f"- Lead Guitarist call-and-response notes: {json.dumps(guitar_part.get('notes', []))}\n\n"
    "Give concise, constructive musical feedback to each of the 5 band members to make Take 2 lock in tighter.",
    schema={
        "type": "object",
        "properties": {
            "overall_assessment": {"type": "string"},
            "keyboardist_feedback": {"type": "string"},
            "drummer_feedback": {"type": "string"},
            "bassist_feedback": {"type": "string"},
            "vocalist_feedback": {"type": "string"},
            "guitarist_feedback": {"type": "string"},
        },
        "required": [
            "overall_assessment",
            "keyboardist_feedback",
            "drummer_feedback",
            "bassist_feedback",
            "vocalist_feedback",
            "guitarist_feedback",
        ],
    },
)
log(f"Conductor Assessment: {conductor_review.get('overall_assessment')}")

phase("5. Band Agents Revise Performance for Take 2 & Render Master Bundle")

vocal_take2, guitar_take2 = await parallel(
    [
        ("vocal", vocal_agent),
        ("guitar", guitar_agent),
    ],
    lambda item: (
        item[1](
            f"The Conductor gave you this feedback on Take 1: '{conductor_review.get('vocalist_feedback')}'. "
            f"And gave the Guitarist: '{conductor_review.get('guitarist_feedback')}'. "
            "Refine your 32-beat vocal melody (12 to 16 notes in A Natural Minor, degrees 1..9) so chord tones land cleanly on downbeats and breathing gaps are crystal clear.",
            schema={
                "type": "object",
                "properties": {
                    "notes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "degree": {"type": "integer"},
                                "start_beat": {"type": "number"},
                                "duration_beats": {"type": "number"},
                                "velocity": {"type": "integer"},
                                "vowel": {"type": "string", "enum": ["ah", "oh", "eh", "ee", "oo"]},
                            },
                            "required": ["degree", "start_beat", "duration_beats", "velocity", "vowel"],
                        },
                    },
                    "revision_summary": {"type": "string"},
                },
                "required": ["notes", "revision_summary"],
            },
        )
        if item[0] == "vocal"
        else item[1](
            f"The Conductor gave you this feedback on Take 1: '{conductor_review.get('guitarist_feedback')}'. "
            f"And gave the Vocalist: '{conductor_review.get('vocalist_feedback')}'. "
            "Refine your 8 to 12 call-and-response guitar notes across the 32 beats so they answer the Vocalist cleanly in the gaps.",
            schema={
                "type": "object",
                "properties": {
                    "notes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "degree": {"type": "integer"},
                                "start_beat": {"type": "number"},
                                "duration_beats": {"type": "number"},
                                "velocity": {"type": "integer"},
                            },
                            "required": ["degree", "start_beat", "duration_beats", "velocity"],
                        },
                    },
                    "revision_summary": {"type": "string"},
                },
                "required": ["notes", "revision_summary"],
            },
        )
    ),
)

log(f"Vocalist Take 2 revision: {vocal_take2.get('revision_summary')}")
log(f"Guitarist Take 2 revision: {guitar_take2.get('revision_summary')}")

# Assemble the multi-agent score specification and render via compose_cli.py
v_degrees = [
    [
        int(n.get("degree", 1)),
        float(max(0.0, min(31.0, n.get("start_beat", 0.0)))),
        float(max(0.25, min(4.0, n.get("duration_beats", 1.0)))),
        int(max(60, min(120, n.get("velocity", 100)))),
        str(n.get("vowel", "ah")),
    ]
    for n in (vocal_take2.get("notes") or vocal_part.get("notes") or [])
]

g_degrees = [
    [
        int(n.get("degree", 5)),
        float(max(0.0, min(31.0, n.get("start_beat", 2.0)))),
        float(max(0.25, min(3.0, n.get("duration_beats", 1.0)))),
        int(max(55, min(115, n.get("velocity", 88)))),
    ]
    for n in (guitar_take2.get("notes") or guitar_part.get("notes") or [])
]

score_spec = {
    "title": "After Hours Ensemble (Multi-Agent Band Session)",
    "genre": "Multi-Agent Soul / Synth-Funk Jam",
    "description": "Composed and rehearsed by 5 separate LLM Band Member Agents (Keyboardist, Drummer, Bassist, Lead Vocalist, Lead Guitarist) under the direction of a Conductor Agent.",
    "key": "A",
    "scale": "natural_minor",
    "bpm": 112,
    "swing": 0.12,
    "humanize_timing": 0.005,
    "humanize_velocity": 5,
    "seed": 707,
    "llm_band_transcript": {
        "keyboardist_take1": keys_part,
        "drummer_take1": drum_part,
        "bassist_take1": bass_part,
        "vocalist_take1": vocal_part,
        "guitarist_take1": guitar_part,
        "conductor_feedback": conductor_review,
        "vocalist_take2_revision": vocal_take2.get("revision_summary"),
        "guitarist_take2_revision": guitar_take2.get("revision_summary"),
    },
    "tracks": {
        "rhodes": {"instrument": "epiano", "gain": 0.80, "pan": -0.15, "chorus": 0.28, "reverb": 0.25, "sidechain": 0.35},
        "vocals": {"instrument": "vocal_lead", "gain": 0.85, "pan": 0.0, "chorus": 0.22, "delay": 0.24, "reverb": 0.30},
        "guitar": {"instrument": "pluck_guitar", "gain": 0.76, "pan": 0.25, "delay": 0.22, "reverb": 0.28},
        "bass": {"instrument": bass_part.get("instrument", "synth_bass"), "gain": 0.88, "pan": 0.0, "reverb": 0.08, "sidechain": 0.45},
        "drums": {"instrument": "drums", "gain": 0.90, "pan": 0.0, "reverb": 0.12},
    },
    "sections": [
        {
            "name": "Intro - Rhythm Section Groove Check",
            "chords": chords_list[:4],
            "beats_per_chord": 4.0,
            "layers": {
                "chords_track": {"track": "rhodes", "rhythm": keys_part.get("rhythm_style", "lofi_comp"), "velocity": 82},
                "bass": {"track": "bass", "style": bass_part.get("bass_style", "boom_bap"), "octave": 2},
                "drums": {"track": "drums", "style": drum_part.get("drum_style", "lofi_chillhop"), "mode": "kick_and_hats"},
            },
        },
        {
            "name": "Main Groove - Full Band Vocal & Guitar Call-and-Response",
            "chords": chords_list,
            "beats_per_chord": 4.0,
            "layers": {
                "chords_track": {"track": "rhodes", "rhythm": keys_part.get("rhythm_style", "lofi_comp"), "velocity": 88},
                "bass": {"track": "bass", "style": bass_part.get("bass_style", "walking_jazz"), "octave": 2},
                "drums": {"track": "drums", "style": drum_part.get("drum_style", "lofi_chillhop"), "mode": "full"},
                "melody": {
                    "track": "vocals",
                    "octave": 5,
                    "degrees": v_degrees,
                },
                "counter_melody": {
                    "track": "guitar",
                    "octave": 5,
                    "degrees": g_degrees,
                },
            },
        },
    ],
}

spec_path = OUT_DIR / "06_after_hours_agent_band_score.json"
spec_path.write_text(json.dumps(score_spec, indent=2), encoding="utf-8")

cmd = [
    shutil.which("python") or "python",
    str(SCRIPTS_DIR / "compose_cli.py"),
    "--spec",
    str(spec_path),
    "--out-dir",
    str(OUT_DIR),
    "--slug",
    "06_after_hours_agent_band",
]
res = subprocess.run(cmd, capture_output=True, text=True, check=True)
log("Rendered 06_after_hours_agent_band bundle successfully!")
print(res.stdout)
