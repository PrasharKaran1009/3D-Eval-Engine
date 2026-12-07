# Run Guide — Start the Server, Voting & Leaderboard

All commands run from the project root (this repo's directory).
> New here? See the **🚀 Getting Started** section in [README.md](./README.md) first.

## 1. Start the server (serves the voting + leaderboard pages)
```bash
python3 main.py --viewer-only --port 8000
```
Leave this terminal running. If you see **"address already in use"**, free the port first:
```bash
lsof -ti:8000 | xargs kill ; python3 main.py --viewer-only --port 8000
```

## 2. Open the pages in your browser
- **Voting (cast votes):**
  `http://127.0.0.1:8000/5A - Subjective Pipeline/preview.html`
- **Leaderboard:**
  `http://127.0.0.1:8000/7 - Leaderboard/leaderboard.html`

## 3. Update the leaderboard from your votes
- Easiest: click the **↻ REFRESH** button on the leaderboard page.
- Or recompute manually (reads existing votes — **no re-voting**):
```bash
python3 "5A - Subjective Pipeline/hybrid.py" && \
python3 "5A - Subjective Pipeline/aggregate.py" && \
python3 "5B - Objective Pipeline/score.py" && \
python3 "6 - Fusion Layer/fuse.py" && \
python3 "7 - Leaderboard/build_leaderboard.py"
```
Then reload the leaderboard page. (`hybrid.py` resolves the VLM-first-pass /
human-review ballots into `final_votes.json`, which `aggregate.py` then reads.
`score.py` re-derives the objective half from the current Layer 5 cache, which
`fuse.py` requires.) This is the exact chain the **↻ REFRESH** button runs.

## First time / fresh clone (build everything once)
`python3 main.py` now runs Layer 5B itself, so the objective scores exist as soon
as the cache is built. Only the vote-dependent steps are left:
```bash
python3 main.py --no-viewer                           # cache meshes + objective scores
python3 "5A - Subjective Pipeline/hybrid.py"          # resolve VLM/human → final_votes.json
python3 "5A - Subjective Pipeline/aggregate.py"       # subjective ELOs (needs votes)
python3 "6 - Fusion Layer/fuse.py"                          # fuse → 1300-centered score
python3 "7 - Leaderboard/build_leaderboard.py"        # render leaderboard.html
```

## Notes
- Live votes are saved to `runs/session/votes.json` (gitignored, seeded from `runs/example/votes.json` on first run; the committed `5A - Subjective Pipeline/votes.json` stays untouched). Re-voting a matchup upserts that voter's ballot on `(matchup_id, voter)`.
- The VLM judge needs an API key in `.env` (gitignored). Human voting needs no key.
