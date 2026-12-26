# Team workflow (agents)

Roles: PM (sets scope) -> Team Lead (splits work, reviews, merges) -> SDE (builds on a branch).

## Ownership
| Area | Owner | Paths |
|---|---|---|
| Shared contract | PM only | `padhke_sunao/schema.py`, `padhke_sunao/patram_client.py` (TL-1 may ADD `HFBackend`) |
| Pipeline | TL-1 | `padhke_sunao/` (prompt, parser, rules, templates, tts, pipeline) |
| Data & eval | TL-2 | `datagen/`, `evaluation/`, `data/` |
| App & submission | TL-3 | `app/`, `notebooks/`, `docs/`, `README.md` |
Tests for each area live in `tests/test_<area>_*.py`.

## Branch / PR rules
1. SDE works in its own worktree: `git -C /home/claude/padhke-sunao worktree add /home/claude/wt/<branch> -b <branch> main`
2. Branch names: `tl1/...`, `tl2/...`, `tl3/...`.
3. SDE commits, runs `python -m pytest -q` in its worktree, reports back to its TL.
4. TL reviews the diff (`git diff main...<branch>`), runs tests, then merges from the main repo dir:
   `git -C /home/claude/padhke-sunao merge --no-ff <branch> -m "Merge <branch>: <summary> | Review: <notes>"`
   If `index.lock` exists, wait a few seconds and retry (other teams merge too). Never leave `main` broken.
5. Never edit files owned by another team; if you need a change there, report it to the PM.
6. No network calls in tests. No real personal data (Aadhaar, PAN, bank, medical) anywhere, ever.
7. Python 3.10+ compatible (Kaggle). Heavy deps (torch, transformers) only lazy-imported inside the GPU code path.
