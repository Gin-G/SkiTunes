from flask import request, flash, redirect, url_for, jsonify, send_file, session
from flask_login import current_user, LoginManager, login_required, login_user, logout_user
import logging
from skitunes import app, db, mail
from skitunes.spotify.models import ski_movie_song_info, Movie
from skitunes.spotify.functions import create_playlist, add_tracks
from skitunes.main.forms import MovieSearchForm
from skitunes.main.search import (parse_filters, paginate_search, spotify_links,
                                  is_mobile, all_production_companies, production_companies)
from skitunes.account.models import User
from skitunes.auth.admin import admin_required
from flask.templating import render_template
from flask_mail import Message

#logger = logging.getLogger(__name__)
#log = logging.getLogger('werkzeug')
#log.setLevel(logging.ERROR)

@app.route('/health')
def health():
    return {'status': 'ok'}, 200

@app.route('/')
def home():
    form = MovieSearchForm()
    if current_user.is_authenticated:
        name = current_user.name
        profile_pic = current_user.profile_pic
        return render_template('skitunes.html', name=name, profile_pic=profile_pic, form=form)
    else:
        return render_template('skitunes.html', form=form)

@app.route('/account')
@login_required
def account():
    return render_template('account.html')

@app.route('/templates/header.html')
def header():
    return render_template('header.html')

@app.route('/static/Logo.png')
def logo():
    filename = 'static/Logo.png'
    return send_file(filename)

@app.route('/templates/navbar.html')
def navbar():
    return render_template('navbar.html', tracks=all_production_companies())

@app.route('/templates/create_playlist.html')
def create_playlist_js():
    return render_template('create_playlist.html')

@app.route('/skitunes')
def skitunes():
    form = MovieSearchForm()
    return render_template('skitunes.html', form = form)

def render_results(filters, endpoint='search', **endpoint_args):
    """Paginated results page, mobile or full layout, for any set of filters."""
    pagination = paginate_search(filters)
    template = 'skibase_lite.html' if is_mobile() else 'skibase.html'
    return render_template(template, tracks=pagination.items, pagination=pagination,
                           filters=filters, page_endpoint=endpoint,
                           page_args=endpoint_args)


@app.route('/skitunes/findmovie')   # old home-page form URL; still works
@app.route('/skitunes/search')       # registered first, so url_for() builds this
def search():
    """Home-page search plus every combination of the table filters."""
    return render_results(parse_filters(request.args))


@app.route('/skitunes/skibase')
@login_required
def skibase():
    return render_results({}, endpoint='skibase')


@app.route('/skitunes/skibase/movie/company/<name>')
@login_required
def prod_co(name):
    return redirect(url_for('search', movie_co=name))


@app.route('/skitunes/skibase/movie/year/<year>')
@login_required
def year(year):
    return redirect(url_for('search', movie_year=year))

@app.route('/skitunes/skibase/movie/<name>')
@login_required
def ski_movie(name):
    movie = db.session.query(Movie).filter(Movie.movie_name == name).first()
    track_list = [movie.songs] if movie else []
    return render_template(
        'movie_info.html',
        movie_info=track_list,
        movie_name=str(name),
        movie_co=movie
    )

@app.route('/skitunes/skibase_lite')
@login_required
def skibase_lite():
    return render_results({}, endpoint='skibase_lite', view='lite')

# Old one-filter-at-a-time URLs (and their mobile "lite" twins). Kept so
# bookmarks and old links still work; they go to the combined search now.
_LEGACY_FILTERS = {
    'filtermovie': None, 'filtermovielite': 'lite',
    'filterskier': None, 'filtersong': None, 'filtersonglite': 'lite',
    'filterartist': None, 'filterartistlite': 'lite', 'filteralbum': None,
    'filtermovieco': None, 'filtermoviecolite': 'lite',
    'filterlocation': None, 'filtertype': None,
}


def _legacy_filter_view(view):
    @login_required
    def legacy():
        args = parse_filters(request.args)
        if view:
            args['view'] = view
        return redirect(url_for('search', **args))
    return legacy


for _name, _view in _LEGACY_FILTERS.items():
    app.add_url_rule(f'/skitunes/{_name}', endpoint=_name,
                     view_func=_legacy_filter_view(_view))

@app.route('/contribute')
def contribute():
    return render_template('contribute.html')


@app.route('/skitunes/likewhat')
@login_required
def like_what():
    return render_template('likewhat.html')

@app.route('/skitunes/create_playlist', methods=['GET', 'POST'])
@login_required
def create_playlist_url():
    spotify_id = session['spotify_user_id']
    playlist_name = request.form['playlist_name']
    track_list = []
    if request.form.get('all_results'):
        # "Add every matching song": rerun the search over all pages, not
        # just the checkboxes on the page being looked at.
        links = spotify_links(parse_filters(request.form))
    else:
        links = request.form.getlist('selected_track')
    for spotify_link in links:
        spotify_track_id = spotify_link.replace("https://open.spotify.com/track/","")
        playlist_value = "spotify:track:" + spotify_track_id
        if playlist_value in track_list:
            pass
        else:
            track_list.append(playlist_value)
    try:
        response = create_playlist(spotify_id, playlist_name)
    except AttributeError:
        flash('Issue creating playlist. Try logging back in to Spotify')
        return redirect(url_for('home'))
    create_code = response.status_code
    response = response.json()
    try:
        new_playlist_uri = response['uri']
    except KeyError:
        flash('Issue creating playlist. Try logging back in to Spotify')
        return redirect(url_for('home'))
    new_playlist_uri = new_playlist_uri.replace('spotify:playlist:','')
    print(track_list)
    print(len(track_list))
    if len(track_list) > 100:
        step = 100
        for i in range(0,len(track_list),step):
            x = i
            short_list = track_list[x:x+step]
            add_track_response = add_tracks(new_playlist_uri, short_list)
            print(add_track_response.json())
    else:
        add_track_response = add_tracks(new_playlist_uri, track_list)
        print(add_track_response.json())
    add_track_response_code = add_track_response.status_code
    if create_code == 201 and add_track_response_code == 201:
        flash('Playlist ' + playlist_name + ' was created and ' + str(len(track_list)) + ' tracks were added.')
        return redirect(url_for('home'))
    elif create_code != 201:
        flash('Error creating new playlist')
        return redirect(url_for('home'))
    elif add_track_response_code != 201:
        flash('Error adding tracks, the playlist was created but is most likely empty')
        return redirect(url_for('home'))

@app.route('/new_entry', methods=['GET', 'POST'])
@admin_required
def new_entry():
    if request.method == 'POST':
        if not request.form['song_name']:
            flash('Please enter all the fields', 'error')
        else:
            try:
                movie = Movie.get_or_create(
                    movie_name=request.form['movie_name'],
                    movie_year=request.form['movie_year'],
                    movie_co=request.form['movie_co'],
                    movie_img_url='None'
                )
                song = ski_movie_song_info(
                    song_name=request.form['song_name'],
                    song_artist=request.form['song_artist'],
                    song_album=request.form['song_album'],
                    song_num=request.form['song_num'],
                    genres=request.form.get('genres', 'Unknown'),
                    spotify_id=request.form['spotify_link'],
                    skier_name=request.form['skier_name'],
                    ski_type=request.form['ski_type'],
                    location=request.form['location'],
                    video_link=request.form['video_link']
                )
                song.movie = movie
                db.session.add(song)
                db.session.commit()
                flash('Record was successfully added')
                return redirect(url_for('skitunes'))
            except Exception:
                db.session.rollback()
                flash('There was an error adding the record. Make sure it does not already exist')
                return redirect(url_for('skitunes'))
    return render_template('new_entry.html')

@app.route('/edit_entry/<entry>', methods=['GET', 'POST'])
@admin_required
def edit_entry(entry):
    song_data = db.session.query(ski_movie_song_info).filter(ski_movie_song_info.db_id == entry)
    if request.method == 'POST':
        if not request.form['song_name']:
            flash('Please enter all the fields', 'error')
        else:
            song = song_data.first()
            if song:
                song.song_name = request.form['song_name']
                song.song_artist = request.form['song_artist']
                song.song_album = request.form['song_album']
                song.song_num = request.form['song_num']
                song.genres = request.form.get('genres', song.genres)
                song.spotify_id = request.form['spotify_link']
                song.skier_name = request.form['skier_name']
                song.ski_type = request.form['ski_type']
                song.location = request.form['location']
                song.video_link = request.form['video_link']
                # Movies are shared by all their songs: point this song at the
                # (possibly new) movie rather than renaming the shared row.
                song.movie = Movie.get_or_create(
                    movie_name=request.form['movie_name'],
                    movie_year=request.form['movie_year'],
                    movie_co=request.form['movie_co'],
                )
                db.session.commit()
                production_companies.clear()
                flash('Record was successfully updated')
            return redirect(url_for('skitunes'))
    return render_template('edit_entry.html', song_data=song_data)

# Form field -> (label in the email, where the current value lives)
CORRECTION_FIELDS = {
    'song_name': ('name', lambda s: s.song_name),
    'song_artist': ('artist', lambda s: s.song_artist),
    'song_album': ('album', lambda s: s.song_album),
    'genres': ('genres', lambda s: s.genres),
    'song_num': ('song #', lambda s: s.song_num),
    'spotify_id': ('Spotify link', lambda s: s.spotify_id),
    'skier_name': ('skier name', lambda s: s.skier_name),
    'movie_name': ('movie name', lambda s: s.movie.movie_name),
    'movie_year': ('movie year', lambda s: s.movie.movie_year),
    'movie_co': ('production company', lambda s: s.movie.movie_co),
    'ski_type': ('segment type', lambda s: s.ski_type),
    'location': ('location', lambda s: s.location),
    'video_link': ('video link', lambda s: s.video_link),
}


@app.route('/correct_entry/<int:entry>', methods=['GET', 'POST'])
@login_required
def submit_correction(entry):
    song = db.get_or_404(ski_movie_song_info, entry)
    if request.method == 'POST':
        changes = []
        for field, (label, current) in CORRECTION_FIELDS.items():
            # The template shows a missing value as "None".
            old, new = str(current(song)), request.form[field].strip()
            if new != old.strip():
                changes.append(f'Original {label}: {old} was suggested to be changed to: {new}')
        if not changes:
            flash('No changes to suggest')
            return redirect(url_for('submit_correction', entry=entry))
        msg = Message('SMS User Correction', recipients=[app.config['CONTACT_EMAIL']])
        msg.body = '\n'.join(
            [f'Song {entry}: {song.song_name}', f'Suggested by: {current_user.email}', ''] + changes)
        try:
            mail.send(msg)
            flash('Email sent with correction suggestions for approval')
        except Exception:
            app.logger.exception('Correction email failed')
            flash('Email send error')
        return redirect(url_for('home'))
    return render_template('correct_entry.html', song_data=[song])

@app.route('/delete_entry/<int:entry>', methods=['GET', 'POST'])
@admin_required
def delete_entry(entry):
    song = db.get_or_404(ski_movie_song_info, entry)
    if request.method == 'POST':
        movie = song.movie
        db.session.delete(song)
        db.session.flush()
        if movie and not db.session.query(ski_movie_song_info).filter_by(movie_id=movie.movie_id).first():
            db.session.delete(movie)
        db.session.commit()
        production_companies.clear()
        flash('Record was deleted')
        return redirect(url_for('home'))
    return render_template('delete_entry.html', song_data=[song])

@app.route('/admin/users')
@admin_required
def admin_users():
    # Get all users
    users = User.query.all()
    return render_template('admin_users.html', users=users)