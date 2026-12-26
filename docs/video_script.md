# Padhke Sunao - video script (2:55, hard limit 3:00)

Recording setup: screen at 1920x1080, browser zoom 110%. Demo: `python -m app.demo --results data/kaggle_results`
(fallback: open the static page from `python -m app.static_demo --results data/kaggle_results --out demo.html`).
Use only synthetic documents from `data/testset/` - no real bills, no real names. Voiceover: calm, slow, simple English.
Numbers in [brackets] come from `data/kaggle_results/metrics.json` (same as docs/writeup_final.md).

| # | Time | On screen | Voiceover |
|---|---|---|---|
| 1 | 0:00-0:20 | Simple illustration or photo (stock/drawn, no real person's document): an older woman at a door holding a printed bill; close-up of the paper; she looks unsure. Text overlay: "Kamla-ben, 62. She cannot read." | "This is Kamla-ben. She is sixty-two, and she cannot read. Every month, papers arrive: the electricity bill, a letter from the bank, a notice from the panchayat. Each one asks her to pay something or do something by some date. She has to find someone to read it for her, and hope they get it right." |
| 2 | 0:20-0:38 | Title card: "Padhke Sunao - read it, say it, never guess". Below: "A user who cannot read cannot catch a wrong answer." | "An app could read it aloud. But here is the danger: if the app says the wrong amount or the wrong date, she cannot catch it. A wrong answer, said confidently, is worse than no answer. So we built Padhke Sunao around one rule: never silently say a wrong value." |
| 3 | 0:38-1:05 | Demo app, Documents tab. Click a CLEAN electricity bill. Image left, green READ badges right. Scroll to Gujarati summary, press play on the Gujarati audio. | "She takes a photo. Patram 1.5, BharatGen's open document model, reads it: what the paper is, who sent it, the amount, the last date, what to do, and the penalty. Every value passes checks before we trust it. Then Sooktam-2 speaks a short summary in Gujarati." *(let 4-5 s of the Gujarati audio play)* |
| 4 | 1:05-1:15 | Same doc, point at the Hindi summary; play 2-3 s of Hindi audio. | "The same summary is available in Hindi." |
| 5 | 1:15-1:50 | **The key moment.** Click a DESTRUCTIVE doc (blurred amount). Zoom in on the blurred amount in the image. Amber UNCLEAR badge with its reason. Play the Gujarati audio where it says the amount could not be read. Text overlay: "It does not guess." | "Now a photo where the amount is blurred. A normal system would still give a number - maybe right, maybe wrong. Padhke Sunao says the amount could not be read, and asks her to get it checked. The parts it could read - the sender, the last date - it still says clearly. This is what zero silent errors means: when we are not sure, we say so." |
| 6 | 1:50-2:25 | Evaluation tab: metrics table. Then a simple slide with the results table from the write-up (All / Clean / Mild / Destructive). Highlight silent error rate. | "We tested on [N_DOCS] synthetic documents: clean ones, mildly damaged ones and badly damaged ones. All are made by our generator - no real personal data. Of the values we spoke as fact, only [SILENT_ERROR_RATE] were wrong. Without our checks it would be [BASELINE_SILENT_ERROR_RATE]. On destroyed fields, we said 'unclear' [UNREADABLE_CAUGHT] of the time. Overall we spoke [COVERAGE] of all fields." |
| 7 | 2:25-2:42 | GitHub repo page: README, `notebooks/kaggle_batch_run.ipynb`, `data/kaggle_results/`. | "Everything is reproducible. One Kaggle notebook on a free GPU regenerates the test set, runs Patram on every document and scores the results. The raw outputs are in the repository, so anyone can check our numbers." |
| 8 | 2:42-2:55 | Back to the illustration of Kamla-ben, now nodding while the phone speaks. End card: "Padhke Sunao - Patram 1.5 + Sooktam-2 - BharatGen Patram Innovision Hackathon - Track 3". Repo link. | "For people who cannot read, trust is everything. Padhke Sunao reads the paper, says what it is sure of, and is honest about the rest." |

## Checklist before recording
- [ ] Real results unzipped into `data/kaggle_results/` (the app must NOT show the yellow SAMPLE banner).
- [ ] `python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json --strict` ran; numbers in scene 6 copied from `docs/writeup_final.md`.
- [ ] Pick the scene 3 and scene 5 documents from the demo subset (the ones with audio): `run_info.json` -> `demo_subset`.
- [ ] If audio is missing for a doc, show the summary text on screen and read it in the voiceover instead.
- [ ] Total length under 3:00 (target 2:55). Export 1080p MP4.
