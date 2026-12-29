import os

# Flask secret key
SECRET_KEY = os.environ.get('FLASK_SECRET')

SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///skitunes.db')
# Base for links in emails. Unset in dev, where the request's own host is used.
PUBLIC_URL = os.environ.get('PUBLIC_URL', '').rstrip('/')
# Browsers won't send the session with another site's form posts.
SESSION_COOKIE_SAMESITE = 'Lax'
SQLALCHEMY_TRACK_MODIFICATIONS = False 

MAIL_SERVER = 'smtp.gmail.com'
MAIL_PORT = 465
MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'NickCo7@gmail.com')
MAIL_DEFAULT_SENDER = MAIL_USERNAME
# Where correction suggestions go.
CONTACT_EMAIL = os.environ.get('CONTACT_EMAIL') or MAIL_USERNAME
MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
MAIL_USE_TLS = False
MAIL_USE_SSL = True
