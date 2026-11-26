---
description: Compose, rehearse, and master a multi-track 12-TET song using the Multi-Agent Band & Conductor workflow.
---

Compose and render a complete multi-track 12-TET musical piece for the user's request using the `music-generation` skill:

1. Coordinate the 5 Band Member Agents (`band-keyboardist`, `band-drummer`, `band-bassist`, `band-vocalist`, `band-soloist`) so each agent listens to the previous agents' parts (Bassist locks to Drummer's kick and Keyboardist's chords; Lead Soloist plays call-and-response fills in the Vocalist's breathing gaps).
2. Have the `band-conductor` agent review Take 1 and give targeted feedback to each band member for Take 2.
3. Save the resulting JSON score specification and run:
   ```bash
   python .agents/skills/music-generation/scripts/compose_cli.py --spec <score.json> --out-dir <out_dir> --slug <slug>
   ```
4. Verify the generated `.wav`, `.mp3`, `.mid`, `.abc`, `.musicxml`, `_rehearsal.json`, `_qa_report.json`, and `_analysis.png` files.
