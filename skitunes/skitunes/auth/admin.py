"""Who may change the catalog. Checked on the server, not just in templates.

Rights belong to the account row, not to an email address, because sign-up
doesn't verify addresses. Grant them with `flask set-admin EMAIL`.
"""
from functools import wraps

import click
from flask import flash, redirect, url_for
from flask_login import current_user, login_required

from skitunes import app, db
from skitunes.account.models import User


def _require(allowed):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not allowed(current_user):
                flash('Unauthorized access')
                return redirect(url_for('home'))
            return view(*args, **kwargs)
        return wrapped
    return decorator


admin_required = _require(lambda user: user.is_admin)
# Import-only accounts can use the import pages but nothing else.
import_required = _require(lambda user: user.is_admin or user.can_import)


@app.cli.command('set-admin')
@click.argument('email')
@click.option('--revoke', is_flag=True, help='Take admin away instead.')
def set_admin(email, revoke):
    """Make an existing account an admin."""
    user = User.query.filter_by(email=email).first()
    if user is None:
        raise click.ClickException('No account with that email')
    user.is_admin = not revoke
    db.session.commit()
    click.echo('Admin removed' if revoke else 'Admin granted')
