from sqlalchemy import Integer, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from skitunes import db


class Movie(db.Model):
    __tablename__ = "movies"
    __table_args__ = (
        # One row per real movie; songs point at it. See get_or_create().
        UniqueConstraint('movie_name', 'movie_year', 'movie_co', name='uq_movies_name_year_co'),
    )
    movie_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    movie_name = db.Column(db.String(200))
    movie_year = db.Column(db.String(10), index=True)
    movie_co = db.Column(db.String(200), index=True)
    movie_img_url = db.Column(db.String(500))
    # Lazy on purpose: songs load their movie eagerly (below), and eager
    # loading back the other way would pull every song of every movie shown.
    songs = relationship("ski_movie_song_info", back_populates="movie",
                         order_by="ski_movie_song_info.db_id")

    @classmethod
    def get_or_create(cls, movie_name, movie_year, movie_co, movie_img_url='None'):
        """Return the existing movie with this name/year/company, or a new one.

        Every place that adds songs must use this; constructing Movie() per
        song creates duplicate movies and breaks the movie/year/company pages.
        """
        movie_name = (movie_name or 'Unknown').strip()
        movie_year = str(movie_year or 'Unknown').strip()
        movie_co = (movie_co or 'Unknown').strip()
        movie = cls.query.filter_by(movie_name=movie_name, movie_year=movie_year,
                                    movie_co=movie_co).first()
        if movie is None:
            movie = cls(movie_name, movie_year, movie_co, movie_img_url)
            db.session.add(movie)
        return movie

    def __init__(self, movie_name, movie_year, movie_co, movie_img_url):
        self.movie_name = movie_name
        self.movie_year = movie_year
        self.movie_co = movie_co
        self.movie_img_url = movie_img_url


class ski_movie_song_info(db.Model):
    __tablename__ = 'songs'
    db_id = db.Column('id', Integer, primary_key=True, autoincrement=True)
    song_name = db.Column(db.String(200))
    song_artist = db.Column(db.String(200))
    song_album = db.Column(db.String(200))
    song_num = db.Column(db.String(50))
    genres = db.Column(db.String(500))
    spotify_id = db.Column(db.String(500))
    skier_name = db.Column(db.String(500))
    movie_id = db.Column(db.Integer, ForeignKey('movies.movie_id'), index=True)
    # Joined by default: every results row shows its movie, so loading it in
    # the same query avoids one extra query per movie (N+1).
    movie = relationship("Movie", back_populates="songs", lazy="joined", innerjoin=False)
    ski_type = db.Column(db.String(200))
    location = db.Column(db.String(500))
    video_link = db.Column(db.String(500))

    def __init__(self, song_name, song_artist, song_album, song_num, genres,
                 spotify_id, skier_name, ski_type, location, video_link):
        self.song_name = song_name
        self.song_artist = song_artist
        self.song_album = song_album
        self.song_num = song_num
        self.genres = genres
        self.spotify_id = spotify_id
        self.skier_name = skier_name
        self.ski_type = ski_type
        self.location = location
        self.video_link = video_link

    def format(self):
        return {
            'id': self.db_id,
            'Song Name': self.song_name,
            'Song Artist': self.song_artist,
            'Song Album': self.song_album,
            'Genres': self.genres,
            'Skier Name': self.skier_name,
            'Movie Name': self.movie.movie_name if self.movie else None,
            'Production Company': self.movie.movie_co if self.movie else None,
            'Movie Year': self.movie.movie_year if self.movie else None,
            'Ski Type': self.ski_type,
            'Location': self.location,
        }
