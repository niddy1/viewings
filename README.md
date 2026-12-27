# Viewings

A shelf of VHS tapes, one for every film I've watched this year. Spines face out; click one to pull it off the shelf and see the cover, my rating and the details. Click the cover to open the film on IMDb.

Plain HTML/CSS/JS. No build step, no dependencies. Lives at `ianandreu.com/viewings`.

## Run locally

`films.json` is loaded with `fetch`, so serve the folder rather than opening the file directly:

```
npx serve .
# or
python3 -m http.server 8000
```

## Update the shelf

### From the site (the VCR)

Type **`vcr`** anywhere on the page (on a phone, open the page with `#vcr` at the end of the URL). A little panel opens:

1. The first time, paste two keys. They're saved in that browser's localStorage only, never in the repo:
   - **GitHub token**: GitHub → Settings → Developer settings → Fine-grained tokens → generate one with access to **only** `niddy1/viewings` and **Contents: Read and write**.
   - **TMDB key**: from [themoviedb.org](https://www.themoviedb.org/settings/api) (the v3 key or the v4 read token).
2. Drop in your PassThePopcorn ratings CSV (`Title, Rating10, WatchedDate, ImdbID`).
3. It keeps only films rated in the shelf's year (`year` in `films.json`), matches them by IMDb id, syncs ratings and dates, and looks up new films on TMDB.
4. For each new film, drag a box around each line of the title on the poster (that's the spine lettering). Skip it and the spine uses a typeface.
5. **Record to shelf** makes one commit with `films.json` and the new posters. GitHub Pages redeploys in about a minute.

Films on the shelf that aren't in the CSV are kept unless you tick them for removal.

### Fixing a janky spine

In a browser where the VCR's GitHub token is saved, pull out any tape and click **✎ Re-mark spine** under "Put it back". On **Title lettering**, redraw the boxes around the title (or clear them to use a typeface). On **Top of spine**, choose what sits above the title: Auto, Studio logo, Picture, Director credit, Sticker or Nothing. For Picture, drag a square over the face you want; for Studio logo, drag to crop the logo, choose whether it prints in colour or one colour, or pick a different studio from TMDB. Watch the preview as you go. **Keep** applies it to the shelf; a **Save N spines** button then commits all your edits in one go. Visitors never see the button, and saving needs the token.

### From the command line

```
TMDB_KEY=your_key node fetch-posters.js path/to/ratings.csv
```

(Node 18+.) Takes the PTP CSV (or an old Letterboxd `diary.csv`), downloads posters into `posters/` and rewrites `films.json`. Re-running only fetches films that are new. Skim `needs_review.txt` afterwards.

Ratings are stored out of 10 as `rating10`; the stars round to the nearest half (8.5 → 4½, 7.5 → 4) and `rating` keeps that star value.

Poster images come from TMDB; film data is theirs too. Their API terms ask for an attribution line, so keep the footer credit if you add one.

## Customising a tape

Any film in `films.json` accepts these optional fields:

| field   | what it does                                            |
|---------|---------------------------------------------------------|
| `font`  | Google Font for the spine title (add it to `index.html`'s font link if it's new) |
| `color` | Any CSS colour for the spine body (default: derived from the poster) |
| `note`  | "Some things I remember", shown in the cover view (the VCR asks for it from 2027 on; the pencil under a tape edits it). Put `*asterisks*` round a spoiler to hide it until it's clicked |
| `tmdbOverride` | (Or use `overrides.json`, keyed `"Title|Year"`, with `"type": "tv"` for TV titles.) Fixes a wrong match: the number from the film's TMDB URL (`themoviedb.org/movie/`**`603`**`-the-matrix`). Re-run `fetch-posters.js` and that film's poster, IMDb link and details are re-fetched from the right movie. |

Spine thickness follows runtime. Spine fonts are picked by genre unless you set `font`.

## Putting it at /viewings

The site uses only relative paths, so it works from any subfolder. Options:

- **GitHub Pages + custom path**: publish this repo with Pages, then have the main site proxy or redirect `/viewings` to it.
- **Same host as the main site**: deploy this repo's contents into a `viewings/` folder of the site (a CI step that copies it over works well).
- **Vercel/Netlify**: deploy this repo as its own project and add a rewrite for `/viewings/*` from the main project.

## Getting around

Click the ticket (or the Vault plate), **Find a tape**, or press `/` to open the **store directory**: every shelf as a tile with its tape count, and a search box that looks through all of them by title, director or year. Picking a result opens that shelf with the tape pulled out. **Surprise me** pulls out a random tape from any shelf.

Every shelf has its own address: `/viewings/2025/`, `/viewings/1990s/`, `/viewings/all/`, and `/viewings/search/?q=disney` for a search shelf (the bare `/viewings/` is the newest year). Every tape has its own link too: the address bar shows `?tape=<IMDb id>` while a tape is out (e.g. `/viewings/2000s/?tape=tt0181875`), so you can share one film. Old `?shelf=` links still work and are rewritten.

## The Rec List

`/viewings/rec-list/` is a shelf of films waiting to be watched, in shrink-wrap, from `recommendations.json`. Type `vcr` there to add one by title or IMDb link. Rate a film and record it from its year shelf, and it leaves this one.

### Something like this

A pulled-out tape can offer films not yet watched. Everyone gets the Rec List picks that go with it: each pick has `like`, the IMDb ids of the tapes it suits, closest first, and picks by the same director count too. No match, no button. In a browser with the TMDB key saved, it also looks further afield (one from the list, then two from outside), leaves out everything already on a shelf, and offers **+ Rec List** to keep one.

## Link previews

Message apps don't run JavaScript, so each shelf folder holds a copy of `index.html` with that shelf's title, description and preview card (`share/<shelf>.jpg`). `make-pages.py` writes them; a GitHub Action (`.github/workflows/pages.yml`) runs it on every push to `main`, so edit `index.html` only. The same Action gives new films their IMDb score (`fill-scores.py`, from IMDb's daily ratings file). The front page is the newest year with a tape on it. A new year gets its folder automatically and previews with its `watched-<year>.png` until you run `python3 make-pages.py --cards` (needs Pillow and Playwright) for a proper card. Search links preview as a generic "Search the store" card: per-search previews would need something like a Cloudflare Worker in front of the site.

## Keyboard

`←` / `→` flip between tapes, `Esc` puts it back. `/` finds a tape, `[` / `]` go to the shelf before / after.
