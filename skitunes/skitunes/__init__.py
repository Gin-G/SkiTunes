from flask import Flask, redirect, request
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_mail import Mail
import os
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.config.from_pyfile('config.py')
# In k8s the app sits behind Cloudflare -> cloudflared -> Traefik. Trust one
# proxy hop's X-Forwarded-* so url_for(_external=True) builds https:// links
# on the public hostname (password-reset emails, OAuth callbacks).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# The OAuth redirect URIs registered with Google and Spotify are on
# www.skimoviesongs.com, so send the bare domain there. /health is exempt so
# probes never get a redirect.
CANONICAL_HOST = 'www.skimoviesongs.com'


@app.before_request
def redirect_bare_domain():
    if request.host == 'skimoviesongs.com' and request.path != '/health':
        return redirect(request.url.replace('://skimoviesongs.com', '://' + CANONICAL_HOST, 1), code=301)
mail = Mail(app)

db = SQLAlchemy(app)
migrate = Migrate(app, db)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_local'

# Only allow insecure OAuth transport in debug/dev mode
if os.environ.get('FLASK_DEBUG', '1') == '1':
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

from skitunes.main import views
from skitunes.auth import views
from skitunes.imports import views
from skitunes.metrics import views
from skitunes.crowd import views
from skitunes.crowd import models as crowd_models  # noqa — needed for migrations
