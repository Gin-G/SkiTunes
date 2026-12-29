import re

import pytest
from itsdangerous import TimestampSigner

from skitunes import app, db, mail
from skitunes.account.models import RESET_TOKEN_MAX_AGE, User

EMAIL = 'rider@example.com'


@pytest.fixture
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, MAIL_SUPPRESS_SEND=True, PUBLIC_URL='')
    mail.state = app.extensions['mail'] = mail.init_mail(app.config, app.debug, True)
    with app.app_context():
        db.drop_all()
        db.create_all()
        db.session.add(User('2', 'Rider', EMAIL, None, 'old-password'))
        db.session.commit()
    return app.test_client()


def request_link(client):
    with mail.record_messages() as sent:
        client.post('/reset_password_request', data={'email': EMAIL})
    assert len(sent) == 1 and sent[0].recipients == [EMAIL]
    assert 'your-email' not in sent[0].sender
    return re.search(r'https?://\S+', sent[0].body).group()


def set_password(client, url, new, confirm=None):
    return client.post(url, data={'password': new, 'confirm_password': confirm or new})


def password_is(password):
    with app.app_context():
        return User.get('2').check_password(password)


def test_pages_render(client):
    assert b'Forgot your password' in client.get('/login_local').data
    assert client.get('/reset_password_request').status_code == 200
    assert b'Choose a new password' in client.get(request_link(client)).data


def test_reset_then_link_is_dead(client):
    url = request_link(client)
    set_password(client, url, 'new-password')
    assert password_is('new-password') and not password_is('old-password')
    set_password(client, url, 'third-password')
    assert password_is('new-password')


def test_mismatched_passwords_change_nothing(client):
    set_password(client, request_link(client), 'new-password', 'different')
    assert password_is('old-password')


def test_tampered_and_expired_links_fail(client, monkeypatch):
    url = request_link(client)
    set_password(client, url[:-3] + 'abc', 'new-password')
    now = TimestampSigner.get_timestamp
    monkeypatch.setattr(TimestampSigner, 'get_timestamp', lambda self: now(self) + RESET_TOKEN_MAX_AGE + 5)
    set_password(client, url, 'new-password')
    assert password_is('old-password')


def test_unknown_email_looks_the_same(client):
    pages = []
    for email in (EMAIL, 'nobody@example.com'):
        with mail.record_messages() as sent:
            pages.append(client.post('/reset_password_request', data={'email': email}, follow_redirects=True).data)
        assert len(sent) == (email == EMAIL)
    assert pages[0] == pages[1]


def test_link_uses_the_public_url_not_the_host_header(client):
    app.config['PUBLIC_URL'] = 'https://ski.example'
    with mail.record_messages() as sent:
        client.post('/reset_password_request', data={'email': EMAIL}, headers={'Host': 'evil.example'})
    assert 'https://ski.example/reset_password/' in sent[0].body and 'evil' not in sent[0].body
