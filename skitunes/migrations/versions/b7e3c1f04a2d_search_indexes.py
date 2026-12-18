"""search indexes and one row per movie

Revision ID: b7e3c1f04a2d
Revises: da9b7690a579
Create Date: 2026-12-16

* B-tree indexes for the join (songs.movie_id) and the exact-match filters
  (movie year, production company).
* Unique (movie_name, movie_year, movie_co): one row per real movie. Every
  code path now uses Movie.get_or_create(); load data with
  load_legacy_data.py, which merges duplicates, before this runs on a DB
  that already has rows.
* On PostgreSQL, trigram GIN indexes so the case-insensitive "contains"
  searches (ILIKE '%term%') can use an index instead of scanning every row.
  pg_trgm is a trusted extension (PG13+), so the database owner can create
  it; CloudNativePG's app user owns the app database.
"""
from alembic import op
import sqlalchemy as sa


revision = 'b7e3c1f04a2d'
down_revision = 'da9b7690a579'
branch_labels = None
depends_on = None

TRIGRAM = {
    'songs': ['song_name', 'song_artist', 'song_album', 'skier_name', 'location', 'ski_type'],
    'movies': ['movie_name', 'movie_co'],
}


def _is_postgres():
    return op.get_bind().dialect.name == 'postgresql'


def upgrade():
    op.create_index('ix_songs_movie_id', 'songs', ['movie_id'])
    op.create_index('ix_movies_movie_year', 'movies', ['movie_year'])
    op.create_index('ix_movies_movie_co', 'movies', ['movie_co'])
    with op.batch_alter_table('movies') as batch:
        batch.create_unique_constraint('uq_movies_name_year_co',
                                       ['movie_name', 'movie_year', 'movie_co'])

    if _is_postgres():
        op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        for table, cols in TRIGRAM.items():
            for col in cols:
                op.execute(f'CREATE INDEX IF NOT EXISTS ix_{table}_{col}_trgm '
                           f'ON {table} USING gin ({col} gin_trgm_ops)')


def downgrade():
    if _is_postgres():
        for table, cols in TRIGRAM.items():
            for col in cols:
                op.execute(f'DROP INDEX IF EXISTS ix_{table}_{col}_trgm')
    with op.batch_alter_table('movies') as batch:
        batch.drop_constraint('uq_movies_name_year_co', type_='unique')
    op.drop_index('ix_movies_movie_co', table_name='movies')
    op.drop_index('ix_movies_movie_year', table_name='movies')
    op.drop_index('ix_songs_movie_id', table_name='songs')
