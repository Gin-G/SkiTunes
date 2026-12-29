"""Who may change the catalog. Checked on the server, not just in templates."""
from functools import wraps

from flask import flash, redirect, url_for
from flask_login import current_user, login_required

ADMIN_EMAILS = {'nickco7@gmail.com', 'sgmorgan16@gmail.com'}
# May also use the import pages, but nothing else.
IMPORT_EMAILS = ADMIN_EMAILS | {'ncote@ucar.edu'}


def is_reserved_email(email):
    """Sign-up doesn't verify addresses, so nobody may register one of these."""
    return (email or '').strip().lower() in IMPORT_EMAILS


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.email not in ADMIN_EMAILS:
            flash('Unauthorized access')
            return redirect(url_for('home'))
        return view(*args, **kwargs)
    return wrapped
