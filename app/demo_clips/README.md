# Demo clips

Clips are not committed (audio). They live in `data/reels/indexed/`; copy them to the presenting laptop's desktop.
Chosen from the 2026-12-06 stage 3 run on the 30-song test index (`engine/docs/EXPERIMENTS.md`): high score and
confidence, speed within 0.5% of the measured label. **Rechecked 2026-12-06 on the 100-song index**: every clip
below is still "No match" at stage 0 and right (song and speed within 0.5%) at stage 3, confidence 0.80-0.91,
0.1-0.4 s per clip. Recheck again if the index is rebuilt (new song list or engine settings).

| # | File | Shows | Expected (stage 3) |
| --- | --- | --- | --- |
| 1 | `kesariya_sped_up.mp3` | sped-up Reel: stage 0 fails, stage 3 finds it | Kesariya, 1.202x, confidence 88% |
| 2 | `ranjha_slowed_reverb.mp3` | "slowed + reverb" | Ranjha, 0.851x, confidence 82% |
| 3 | live mic | phone/laptop speaker playing clip 1 or 2 into the mic | to be tested in the room |

Backups: `pasoori_sped_up.mp3` (1.207x, 91%), `channa_mereya_slowed_reverb.mp3` (0.899x, 80%),
`apna_bana_le_slowed_reverb.mp3` (0.901x, 84%).
Avoid: `satranga_slowed_reverb.mp3` (time-stretched, wrong speed), `chaleya_sped_up.mp3` and
`srivalli_slowed_reverb.mp3` (No match).
