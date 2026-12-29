#!/usr/bin/env python3
"""
Load the legacy SQLite DB (the Oracle VM's instance/skitunes.db) into the
current schema, cleaning the data on the way in.

    # schema first (Postgres or SQLite), then load:
    flask db upgrade
    DATABASE_URL=postgresql://... python3 load_legacy_data.py \
        --sqlite /path/to/skitunes.db --csv SkiMovieSongs.csv

What it fixes compared with the old migrate_data.py:
  * One `movies` row per real movie (name, year, company) instead of one per
    song: 317 movies, not 4,409. Movie, year and company pages depend on this.
  * Rows whose movie name contained a comma were split wrongly when the CSV
    was first imported, shifting every column by one ("Been There, Done That"
    became name '"Been There', year ' Done That"'). Those rows are rebuilt from
    the matching row of the original CSV.
  * UTF-8 text that had been decoded as cp1252 ("Sigur RÃ³s") is repaired
    ("Sigur Rós").
  * The CSV header row that was imported as data is skipped.
  * Spotify links lose the "?si=" tracking suffix.

SkiMovieSongs.csv is no longer in the working tree; get it with
    git show 5343d3f:skitunes/SkiMovieSongs.csv > SkiMovieSongs.csv

Refuses to run if the target already has songs, so it can't double-insert.
"""
import argparse
import csv
import os
import re
import sqlite3
import sys

YEAR_RE = re.compile(r'^(19|20)\d\d$')
MOJIBAKE_MARKERS = ('Ã', 'Â', 'â€', 'Å', 'Ä')


def fix_mojibake(s):
    """Undo UTF-8 that was decoded as cp1252/latin-1. Leaves clean text alone."""
    if not s or not any(m in s for m in MOJIBAKE_MARKERS):
        return s
    raw = bytearray()
    for ch in s:
        try:
            raw += ch.encode('cp1252')
        except UnicodeEncodeError:
            if ord(ch) < 256:
                raw.append(ord(ch))
            else:
                return s
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return s


def clean(s, default=''):
    if s is None:
        return default
    s = fix_mojibake(str(s)).strip()
    return s if s else default


def clean_name(s, default=''):
    """Movie names: also drop stray CSV quoting, e.g. '"600\"\"\"' -> '600'."""
    s = clean(s, default).replace('""', '"').strip('"').strip()
    return s if s else default


def clean_spotify(link):
    link = clean(link)
    if not link or link == 'Not Found':
        return 'Not Found'
    return link.split('?', 1)[0]


def load_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f))
    return rows[1:]


def plan_repairs(songs, movie_by_song, csv_rows):
    """Map each column-shifted DB row (song id) to its CSV row.

    A comma in a quoted movie name shifted every later column by one per
    comma, so the shifted values can't be trusted to match on. Instead, group
    the broken rows by the surviving start of the movie name and pair them,
    in order, with that movie's CSV rows. Groups whose counts differ are left
    for the caller to report.
    """
    groups = {}
    for row in songs:
        m = movie_by_song.get(int(row['id']))
        if m is None or YEAR_RE.match(clean(m['Movie Year'])) or clean(m['Movie Year']) == '#N/A':
            continue
        if clean_name(m['Movie Name']).lstrip('\ufeff') == 'Movie Name':
            continue
        groups.setdefault(clean_name(m['Movie Name']), []).append(int(row['id']))

    plan, failed = {}, {}
    for prefix, ids in groups.items():
        cands = [r for r in csv_rows if clean_name(r[0]) == prefix
                 or clean_name(r[0]).startswith(prefix + ',')]
        if len(cands) != len(ids):
            cands = [r for r in csv_rows if clean_name(r[0]).startswith(prefix)]
        if len(cands) == len(ids):
            plan.update(zip(ids, cands))
        else:
            failed[prefix] = (len(ids), len(cands))
    return plan, failed


def run(sqlite_path, csv_path, create_tables):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, script_dir)
    from skitunes import app, db
    from skitunes.spotify.models import Movie, ski_movie_song_info
    from skitunes.account.models import User

    src = sqlite3.connect(sqlite_path)
    src.row_factory = sqlite3.Row
    songs = src.execute('SELECT * FROM "Ski Movie Tunes Info" ORDER BY id').fetchall()
    movie_rows = src.execute('SELECT * FROM movie_details').fetchall()
    users = src.execute('SELECT * FROM "Users"').fetchall()
    src.close()
    movie_by_song = {int(m['parent_id']): m for m in movie_rows if m['parent_id'] is not None}
    csv_rows = load_csv(csv_path) if csv_path else []

    with app.app_context():
        if create_tables:
            db.create_all()
        if db.session.query(ski_movie_song_info).count():
            sys.exit('Target DB already has songs; refusing to double-insert. '
                     'Drop the data first.')

        plan, failed = plan_repairs(songs, movie_by_song, csv_rows)
        movies = {}          # (name, year, co) -> Movie
        repaired, unrepaired, skipped = 0, [], 0
        n_songs = 0

        for row in songs:
            m = movie_by_song.get(int(row['id']))
            name = clean_name(m['Movie Name'] if m else None, 'Unknown')
            year = clean(m['Movie Year'] if m else None, 'Unknown')
            if year == '#N/A':
                year = 'Unknown'
            co = clean(m['Production Company'] if m else None, 'Unknown')
            img = clean(m['Movie Cover URL'] if m else None, 'None')

            song = dict(
                song_name=clean(row['Song Title']),
                song_artist=clean(row['Song Artist']),
                song_album=clean(row['Album']),
                song_num=clean(row['Song Number']),
                genres=clean(row['Genres'], 'Unknown'),
                spotify_id=clean_spotify(row['Spotify Link']),
                skier_name=clean(row['Skier Name']),
                ski_type=clean(row['Primary Ski Style']),
                location=clean(row['Location']),
                video_link=clean(row['Link to segment'], 'Unknown'),
            )

            if name.lstrip('\ufeff') == 'Movie Name' and year == 'Movie Year':
                skipped += 1          # header row imported as data
                continue

            r = plan.get(int(row['id']))
            if r is not None:
                name, year, co = clean_name(r[0]), clean(r[1]), clean(r[2])
                song.update(
                    song_num=clean(r[3]), song_artist=clean(r[4]),
                    song_name=clean(r[5]), song_album=clean(r[6]),
                    spotify_id=clean_spotify(r[7]), skier_name=clean(r[8]),
                    location=clean(r[10]), genres='Unknown', ski_type='',
                )
                repaired += 1
            elif year != 'Unknown' and not YEAR_RE.match(year):
                unrepaired.append((row['id'], name, year))
                year = 'Unknown'

            key = (name, year, co)
            movie = movies.get(key)
            if movie is None:
                movie = Movie(movie_name=name, movie_year=year, movie_co=co,
                              movie_img_url=img)
                movies[key] = movie
                db.session.add(movie)

            s = ski_movie_song_info(**song)
            s.movie = movie
            db.session.add(s)
            n_songs += 1
            if n_songs % 1000 == 0:
                db.session.flush()

        for u in users:
            user = User(user_id=u['id'], name=clean(u['Name']), email=clean(u['Email']),
                        profile_pic=u['Picture'], pwd='')
            user.pwd = u['pwd']            # already hashed: copy as-is, don't re-hash
            db.session.add(user)

        db.session.commit()

    print(f'songs: {n_songs}  movies: {len(movies)}  users: {len(users)}')
    print(f'repaired shifted rows: {repaired}  header rows skipped: {skipped}')
    if unrepaired:
        print(f'{len(unrepaired)} shifted rows had no CSV match (year set to Unknown):')
        for prefix, (n_db, n_csv) in failed.items():
            print(f'   {prefix!r}: {n_db} DB rows vs {n_csv} CSV rows')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sqlite', required=True, help='legacy skitunes.db')
    p.add_argument('--csv', help='SkiMovieSongs.csv, used to repair shifted rows')
    p.add_argument('--create-tables', action='store_true',
                   help='db.create_all() first (local testing only; use flask db upgrade otherwise)')
    a = p.parse_args()
    run(a.sqlite, a.csv, a.create_tables)
