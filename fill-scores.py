#!/usr/bin/env python3
"""Give new tapes their IMDb score.

The VCR can't: TMDB has no IMDb scores, and a browser can't read IMDb from another site. IMDb publishes every
title's score and vote count as one file, free for personal, non-commercial use, refreshed daily
(https://developer.imdb.com/non-commercial-datasets/), so this reads that and fills in `imdbRating` and
`imdbVotes` on the films that have none. A score already there is never touched (Ian: no refreshing).

.github/workflows/pages.yml runs it on every push to main and once a week (for films too new to have a score).
By hand:  python3 fill-scores.py [path to a title.ratings.tsv.gz]
Standard library only.
"""
import glob
import gzip
import json
import os
import sys
import urllib.request

URL = 'https://datasets.imdbws.com/title.ratings.tsv.gz'
ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    shelves, wanted = {}, set()
    for path in sorted(glob.glob(os.path.join(ROOT, 'films*.json')) + glob.glob(os.path.join(ROOT, 'vault-*.json'))):
        with open(path, encoding='utf-8') as f:
            shelves[path] = json.load(f)
        wanted |= {f['imdb'] for f in shelves[path]['films'] if f.get('imdb') and f.get('imdbRating') is None}
    if not wanted:
        print('every tape has a score')
        return
    if len(sys.argv) > 1:
        src = open(sys.argv[1], 'rb')
    else:
        src = urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'viewings'}), timeout=60)
    scores = {}
    with src, gzip.open(src, 'rt', encoding='utf-8') as rows:
        if next(rows).split() != ['tconst', 'averageRating', 'numVotes']:
            sys.exit('the IMDb file is not laid out as expected; nothing changed')
        for row in rows:
            tt, rating, votes = row.rstrip('\n').split('\t')
            if tt in wanted:
                scores[tt] = (json.loads(rating.removesuffix('.0')), int(votes))  # 7, not 7.0: as the VCR writes it
    for path, data in shelves.items():
        changed = False
        for f in data['films']:
            if f.get('imdbRating') is None and f.get('imdb') in scores:
                f['imdbRating'], f['imdbVotes'] = scores[f['imdb']]
                changed = True
                print(f"{f['title']}: {f['imdbRating']} ({f['imdbVotes']:,})")
        if changed:
            with open(path, 'w', encoding='utf-8') as out:
                out.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print(f'{len(scores)} filled, {len(wanted) - len(scores)} not scored on IMDb yet')


if __name__ == '__main__':
    main()
