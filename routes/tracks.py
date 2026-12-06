"""Member 2 - Track Catalogue blueprint."""
import mysql.connector
from flask import Blueprint, flash, redirect, render_template, request, url_for

from db import get_connection

tracks_bp = Blueprint("tracks", __name__, url_prefix="/tracks")
PER_PAGE = 50


@tracks_bp.app_template_filter("duration")
def duration(ms):
    seconds = int(ms) // 1000
    return f"{seconds // 60}:{seconds % 60:02d}"


def fetch_all(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


@tracks_bp.route("/")
def catalogue():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "")
    media = request.args.get("media_type", "")
    page = max(request.args.get("page", 1, type=int), 1)

    where, params = [], []
    if q:
        where.append("(TrackName LIKE %s OR ArtistName LIKE %s OR AlbumTitle LIKE %s)")
        params += [f"%{q}%"] * 3
    if genre:
        where.append("Genre = %s")
        params.append(genre)
    if media:
        where.append("MediaType = %s")
        params.append(media)
    clause = ("WHERE " + " AND ".join(where)) if where else ""

    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        total = fetch_all(
            cur, f"SELECT COUNT(*) AS n FROM Track_Catalog_View {clause}", params
        )[0]["n"]
        tracks = fetch_all(
            cur,
            f"SELECT * FROM Track_Catalog_View {clause} "
            "ORDER BY TrackId LIMIT %s OFFSET %s",
            params + [PER_PAGE, (page - 1) * PER_PAGE],
        )
        genres = fetch_all(cur, "SELECT GenreId, Name FROM Genre ORDER BY Name")
        media_types = fetch_all(
            cur, "SELECT MediaTypeId, Name FROM MediaType ORDER BY Name"
        )
        albums = fetch_all(
            cur,
            "SELECT al.AlbumId, al.Title, ar.Name AS Artist "
            "FROM Album al JOIN Artist ar ON al.ArtistId = ar.ArtistId "
            "ORDER BY ar.Name, al.Title",
        )
    finally:
        conn.close()

    return render_template(
        "tracks.html",
        tracks=tracks, total=total, page=page,
        has_next=page * PER_PAGE < total,
        q=q, genre=genre, media=media,
        genres=genres, media_types=media_types, albums=albums,
    )


@tracks_bp.route("/add", methods=["POST"])
def add_track():
    f = request.form
    try:
        name = f["name"].strip()
        album_id = int(f["album_id"])
        media_type_id = int(f["media_type_id"])
        genre_id = int(f["genre_id"])
        composer = f.get("composer", "").strip() or None
        seconds = int(f["seconds"])
        unit_price = float(f["unit_price"])
        if not name or seconds <= 0 or unit_price < 0:
            raise ValueError
    except (KeyError, ValueError):
        flash("Please fill in all required fields with valid values.", "error")
        return redirect(url_for("tracks.catalogue"))

    conn = get_connection()
    try:
        cur = conn.cursor()
        # Track.TrackId is not AUTO_INCREMENT, so generate the next id in the same statement
        cur.execute(
            "INSERT INTO Track "
            "(TrackId, Name, AlbumId, MediaTypeId, GenreId, Composer, Milliseconds, Bytes, UnitPrice) "
            "SELECT COALESCE(MAX(TrackId), 0) + 1, %s, %s, %s, %s, %s, %s, %s, %s FROM Track",
            (name, album_id, media_type_id, genre_id, composer,
             seconds * 1000, seconds * 40000, unit_price),
        )
        conn.commit()
        flash(f"Track '{name}' added.", "ok")
    except mysql.connector.Error as e:
        conn.rollback()
        flash(f"Database error: {e}", "error")
    finally:
        conn.close()
    return redirect(url_for("tracks.catalogue"))