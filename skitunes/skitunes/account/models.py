import hashlib
import uuid
from flask import current_app
from flask_login import UserMixin
from itsdangerous import BadSignature, URLSafeTimedSerializer
from skitunes import db
from werkzeug.security import generate_password_hash, check_password_hash

# Every Google account used to be created with this password, and it is in the
# public git history. It must never sign anyone in.
LEAKED_GOOGLE_PASSWORD = 'Nonethisisgoogle'

RESET_TOKEN_MAX_AGE = 3600  # seconds


def _reset_serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='password-reset')


class User(db.Model, UserMixin):
    __tablename__ = 'Users'
    user_id = db.Column('id', db.String(100), primary_key=True)
    name = db.Column('Name', db.String(100))
    email = db.Column('Email', db.String(100), unique=True)
    profile_pic = db.Column('Picture', db.String(100))
    pwd = db.Column(db.String(300), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    can_import = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    def get_id(self):
        return self.user_id
        
    def __init__(self, user_id, name, email, profile_pic, pwd):
        self.user_id = user_id
        self.name = name
        self.email = email
        self.profile_pic = profile_pic
        self.pwd = generate_password_hash(pwd)  # Hash the password

    def check_password(self, password):
        if password == LEAKED_GOOGLE_PASSWORD:
            return False
        return check_password_hash(self.pwd, password)

    def set_password(self, password):
        self.pwd = generate_password_hash(password)

    def _password_fingerprint(self):
        return hashlib.sha256(self.pwd.encode()).hexdigest()[:16]

    def generate_reset_token(self):
        """A signed link token. Nothing is stored: it expires by timestamp, and
        changing the password changes the fingerprint, so it works only once."""
        return _reset_serializer().dumps([self.user_id, self._password_fingerprint()])

    @classmethod
    def verify_reset_token(cls, token):
        try:
            user_id, fingerprint = _reset_serializer().loads(token, max_age=RESET_TOKEN_MAX_AGE)
        except BadSignature:  # includes expired
            return None
        user = cls.get(user_id)
        if user and user._password_fingerprint() == fingerprint:
            return user
        return None

    @staticmethod
    def get(user_id):
        user = User.query.filter(User.user_id == user_id).first()
        if not user:
            return None
        return user
    
    @classmethod
    def create(cls, user_id, name, email, profile_pic, pwd):
        # Remove the user_id generation since we're now passing it in
        existing_user = cls.query.filter_by(email=email).first()
        if existing_user:
            raise ValueError('Email already registered')

        user = cls(
            user_id=user_id,
            name=name,
            email=email,
            profile_pic=profile_pic,
            pwd=pwd
        )
        db.session.add(user)
        db.session.commit()
        
        return user