"""Run from the repo root: python -m pytest tests"""
import os
import sys
import tempfile

os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(tempfile.mkdtemp(), 'test.db')
os.environ['FLASK_SECRET'] = 'test'
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'skitunes'))

import pytest

from skitunes import app, db
from skitunes.account.models import LEAKED_GOOGLE_PASSWORD, User
from skitunes.auth import views as auth_views
from skitunes.spotify.models import Movie, ski_movie_song_info as Song

ADMIN = 'nickco7@gmail.com'


@pytest.fixture
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.drop_all()
        db.create_all()
        db.session.add(User('1', 'Admin', ADMIN, None, LEAKED_GOOGLE_PASSWORD))
        db.session.add(User('2', 'Rider', 'rider@example.com', None, 'rider-pass'))
        song = Song('Song', 'Artist', 'Album', '1', 'Rock', 'x', 'Skier', 'Powder', 'Alta', 'v')
        song.movie = Movie.get_or_create('Film', '2001', 'Co')
        db.session.add(song)
        db.session.commit()
    return app.test_client()


def login(client, email, password):
    client.post('/login_local', data={'email': email, 'password': password})
    with client.session_transaction() as s:
        return s.get('_user_id')


def as_user(client, user_id):
    with client.session_transaction() as s:
        s['_user_id'] = user_id
        s['_fresh'] = True


def songs():
    with app.app_context():
        return [s.song_name for s in Song.query.all()]


FORM = dict(song_name='Changed', song_artist='a', song_album='b', song_num='1', spotify_link='x',
            skier_name='s', ski_type='t', location='l', video_link='v',
            movie_name='Film', movie_year='2001', movie_co='Co')


def test_leaked_password_signs_nobody_in(client):
    assert login(client, ADMIN, LEAKED_GOOGLE_PASSWORD) is None


def test_ordinary_password_still_works(client):
    assert login(client, 'rider@example.com', 'rider-pass') == '2'


def test_non_admin_cannot_change_the_catalog(client, monkeypatch):
    as_user(client, '2')
    client.post('/edit_entry/1', data=FORM)
    client.post('/delete_entry/1')
    assert client.get('/bulkImport').location == '/'
    assert songs() == ['Song']


def test_admin_can_edit_and_delete(client):
    as_user(client, '1')
    client.post('/edit_entry/1', data=FORM)
    assert songs() == ['Changed']
    client.post('/delete_entry/1')
    assert songs() == []


@pytest.mark.parametrize('email', ['ncote@ucar.edu', 'Ncote@UCAR.edu'])
def test_privileged_email_cannot_be_registered(client, email):
    client.post('/register', data=dict(name='Mallory', email=email, password='longenough',
                                       confirm_password='longenough'))
    with app.app_context():
        assert User.query.count() == 2


def test_anyone_else_can_register(client):
    client.post('/register', data=dict(name='New', email='new@example.com', password='longenough',
                                       confirm_password='longenough'))
    with app.app_context():
        assert User.query.filter_by(email='new@example.com').count() == 1


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def test_google_sign_in_gets_an_unguessable_password(client, monkeypatch):
    monkeypatch.setattr(auth_views, 'get_google_provider_cfg', lambda: {
        'token_endpoint': 'https://g/token', 'userinfo_endpoint': 'https://g/me'})
    monkeypatch.setattr(auth_views.requests, 'post', lambda *a, **k: FakeResponse(
        {'access_token': 't', 'token_type': 'Bearer'}))
    monkeypatch.setattr(auth_views.requests, 'get', lambda *a, **k: FakeResponse(
        {'email_verified': True, 'sub': '99', 'email': 'g@example.com', 'picture': 'p', 'given_name': 'G'}))
    assert client.get('/login/callback?code=abc').status_code == 302
    with client.session_transaction() as s:
        assert s['_user_id'] == '99'
    client.get('/logout')
    assert login(client, 'g@example.com', LEAKED_GOOGLE_PASSWORD) is None
