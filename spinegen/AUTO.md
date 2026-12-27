# Drawing spines unattended

For the Claude run that `.github/workflows/spines.yml` wakes after an upload (Ian, 27 Dec 2026: he trusts the spines and wants them made without having to ask). Nobody is watching, so don't stop to ask; when unsure, take the safer choice and say so in the summary.

1. `git fetch origin main` and work from the newest `main`. Run `python3 spinegen/needs.py`. That list is the job; if it is empty, stop there. Names in the request that woke you are only a hint.
2. Read "Designed spine images" in `CLAUDE.md`, above all: lift first, never guess a name, the target mix, troublesome titles, and the Disney clamshells. Needs Pillow, NumPy and OpenCV (`pip install pillow numpy opencv-python-headless`).
3. **`spine <id>`**: look at the poster, write a spec in `tapes.py` (just before `recs.py` is run; the 22-25 Dec 2026 block is a good model), render it, and **look at the picture** next to the others, at full size and at 250px tall. Two tries at a stubborn title, then a stand-in and a row in `data/logos-wanted.md`.
4. **`logo <file>`**: put Ian's picture on that film's spine with `Pic(...)`, render, look, and take its row off the wanted list. Names on the list end in `.png`; if his file is another type, point `Pic` at the file he saved.
5. Change only spines: `spinegen/`, `posters/*-spine-b.jpg`, `posters/spines.json`, `data/logos-wanted.md`, and a line in `CLAUDE.md` if there is something worth keeping. Never touch ratings, dates, shelves, notes or posters. Restore any other spine that a render changed.
6. Commit, `git fetch origin main`, rebase if it moved (he may be saving notes at the same time), re-run `needs.py`, and push to `main`. Never force. If another run has already made a spine, keep the one that is there.
7. Finish with a short summary: what was drawn, and any title added to the wanted list.
