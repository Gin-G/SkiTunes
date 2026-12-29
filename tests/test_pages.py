import pytest

from skitunes import app, db, mail
from skitunes.account.models import User
from skitunes.main.views import CORRECTION_FIELDS
from skitunes.spotify.models import Movie, ski_movie_song_info as Song

OLD = dict(song_name="Rock 'n' Roll", song_artist='AC', song_album='HV', genres='Rock', song_num='1',
           spotify_id='x', skier_name='Skier', movie_name='Film', movie_year='2001', movie_co='Co',
           ski_type='Powder', location='Alta', video_link='v')


@pytest.fixture
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, MAIL_SUPPRESS_SEND=True,
                      CONTACT_EMAIL='owner@example.com')
    app.extensions['mail'] = mail.state = mail.init_mail(app.config, app.debug, True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        for uid in ('1', '2'):
            user = User(uid, 'U' + uid, f'u{uid}@example.com', None, 'password')
            user.is_admin = uid == '1'
            db.session.add(user)
        song = Song(**{k: v for k, v in OLD.items() if not k.startswith('movie')})
        song.movie = Movie.get_or_create('Film', '2001', 'Co')
        db.session.add(song)
        db.session.commit()
    return app.test_client()


def as_user(client, user_id):
    with client.session_transaction() as s:
        s['_user_id'] = user_id


def correct(client, **changes):
    with mail.record_messages() as sent:
        client.post('/correct_entry/1', data={**OLD, **changes})
    return sent


@pytest.mark.parametrize('user', [None, '1', '2'])
@pytest.mark.parametrize('url', ['/', '/contribute', '/login_local', '/register', '/health', '/account',
                                 '/skitunes/search', '/skitunes/search?view=lite', '/skitunes/suggest',
                                 '/skitunes/pending', '/correct_entry/1', '/skitunes/skibase/movie/Film',
                                 '/templates/navbar.html'])
def test_pages_render(client, url, user):
    if user:
        as_user(client, user)
    # Signed-in visitors are sent home from the sign-in pages.
    away = user and url in ('/login_local', '/register')
    assert client.get(url).status_code == (302 if away else 200)


@pytest.mark.parametrize('url', ['/edit_entry/1', '/delete_entry/1', '/new_entry', '/admin/users',
                                 '/skitunes/bulk_import'])
def test_admin_pages_render(client, url):
    as_user(client, '1')
    assert client.get(url).status_code == 200


def test_anonymous_visitors_cannot_send_corrections(client):
    assert correct(client, song_name='Changed') == []


@pytest.mark.parametrize('field', list(CORRECTION_FIELDS))
def test_each_correction_shows_its_own_old_value(client, field):
    as_user(client, '2')
    [msg] = correct(client, **{field: 'NEW'})
    assert msg.recipients == ['owner@example.com']
    changes = [l for l in msg.body.splitlines() if l.startswith('Original')]
    assert len(changes) == 1 and f': {OLD[field]} was' in changes[0] and changes[0].endswith(': NEW')


def test_unchanged_correction_sends_nothing(client):
    as_user(client, '2')
    assert correct(client) == []


def test_edit_links_are_for_admins_only(client):
    as_user(client, '2')
    page = client.get('/skitunes/search').data
    assert b'/correct_entry/1' in page and b'/edit_entry/1' not in page
    as_user(client, '1')
    assert b'/edit_entry/1' in client.get('/skitunes/search').data
