"""One search for every browse, search and filter page.

All the old endpoints (findmovie, filtersong, filterartist, ..., skibase) used
to run their own unpaginated query. They now all go through search_query():
filters combine, matching is case-insensitive, and results are paginated.
"""
import time

from flask import request
from sqlalchemy import select

from skitunes import db
from skitunes.spotify.models import Movie, ski_movie_song_info as Song

# URL parameter -> column. Text filters match anywhere in the value, any case.
TEXT_FILTERS = {
    'song_name': Song.song_name,
    'song_artist': Song.song_artist,
    'song_album': Song.song_album,
    'skier_name': Song.skier_name,
    'location': Song.location,
    'ski_type': Song.ski_type,
    'movie_name': Movie.movie_name,
    'movie_co': Movie.movie_co,
}
YEAR_FILTERS = ('movie_year', 'movie_year2')
ALL_FILTERS = tuple(TEXT_FILTERS) + YEAR_FILTERS

PER_PAGE_DEFAULT = 50
PER_PAGE_MAX = 500
MAX_TERM_LEN = 100

MOBILE_AGENTS = ('iphone', 'android', 'mobile')


def is_mobile():
    if request.args.get('view') in ('lite', 'full'):
        return request.args['view'] == 'lite'
    ua = (request.headers.get('User-Agent') or '').lower()
    return any(m in ua for m in MOBILE_AGENTS)


def _year(value):
    try:
        y = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return y if 1900 <= y <= 2100 else None


def parse_filters(args):
    """Non-empty filters from the query string, trimmed. Unknown keys ignored."""
    filters = {}
    for key in ALL_FILTERS:
        value = (args.get(key) or '').strip()[:MAX_TERM_LEN]
        if value:
            filters[key] = value
    return filters


def _like(term):
    escaped = term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return f'%{escaped}%'


def search_query(filters):
    """SELECT for songs matching every filter, each with its movie, in order."""
    stmt = select(Song).join(Song.movie)
    for key, column in TEXT_FILTERS.items():
        if key in filters:
            stmt = stmt.where(column.ilike(_like(filters[key]), escape='\\'))

    y1, y2 = _year(filters.get('movie_year')), _year(filters.get('movie_year2'))
    if y1 or y2:
        lo, hi = sorted((y1 or y2, y2 or y1))
        # movie_year is a string column; compare against the exact strings so
        # the index on it can be used.
        stmt = stmt.where(Movie.movie_year.in_([str(y) for y in range(lo, hi + 1)]))

    return stmt.order_by(Movie.movie_name, Movie.movie_year, Song.db_id)


def paginate_search(filters, page=None, per_page=None):
    page = page or request.args.get('page', 1, type=int)
    per_page = per_page or request.args.get('per_page', PER_PAGE_DEFAULT, type=int)
    return db.paginate(search_query(filters), page=page, per_page=per_page,
                       max_per_page=PER_PAGE_MAX, error_out=False)


def spotify_links(filters):
    """Every playable Spotify link in the full result set, for playlists."""
    stmt = search_query(filters).with_only_columns(Song.spotify_id)
    links = db.session.execute(stmt).scalars()
    return [l for l in links if l and l.startswith('https://open.spotify.com/track/')]


class _TTLCache:
    """Tiny per-process cache for values that change rarely (e.g. the navbar)."""

    def __init__(self, ttl):
        self.ttl, self.value, self.expires = ttl, None, 0.0

    def get(self, compute):
        now = time.monotonic()
        if self.value is None or now >= self.expires:
            self.value, self.expires = compute(), now + self.ttl
        return self.value

    def clear(self):
        self.value, self.expires = None, 0.0


production_companies = _TTLCache(ttl=600)


def all_production_companies():
    def compute():
        rows = db.session.execute(
            select(Movie.movie_co).distinct().order_by(Movie.movie_co)).scalars()
        return [co for co in rows if co and co != 'Unknown']
    return production_companies.get(compute)
