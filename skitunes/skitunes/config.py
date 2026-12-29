import os

# Flask secret key
SECRET_KEY = os.environ.get('FLASK_SECRET')

SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///skitunes.db')
# Base for links in emails. Unset in dev, where the request's own host is used.
PUBLIC_URL = os.environ.get('PUBLIC_URL', '').rstrip('/')
SQLALCHEMY_TRACK_MODIFICATIONS = False 

MAIL_SERVER = 'smtp.gmail.com'
MAIL_PORT = 465
MAIL_USERNAME = 'NickCo7@gmail.com'
MAIL_DEFAULT_SENDER = 'NickCo7@gmail.com'
MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
MAIL_USE_TLS = False
MAIL_USE_SSL = True
LOG_TYPE = "watched"
LOG_LEVEL = "INFO"
LOG_DIR = "./log"
LOG_MAX_BYTES = 10 * 1024 * 1024
LOG_COPIES = 3
APP_LOG_NAME = "skimoviesongs.log"
WWW_LOG_NAME = "skimoviesongs_www.log"