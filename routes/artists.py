
"""Member 1 - Artist & Album Management."""

import mysql.connector
from flask import Blueprint, flash, redirect, render_template, request, url_for

from db import get_connection

artists_bp = Blueprint("artists", __name__, url_prefix="/artists")


# ---------- Database helpers ----------

def query(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True, buffered=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------- 1. Display and search artists ----------

@artists_bp.route("/")
def artists():
    search = request.args.get("q", "").strip()

    sql = """
        SELECT
            ar.ArtistId,
            ar.Name,
            COUNT(al.AlbumId) AS AlbumCount
        FROM Artist ar
        LEFT JOIN Album al ON ar.ArtistId = al.ArtistId
        WHERE ar.Name LIKE %s
        GROUP BY ar.ArtistId, ar.Name
        ORDER BY ar.Name
    """

    rows = query(sql, (f"%{search}%",))

    return render_template(
        "artists.html",
        artists=rows,
        search=search
    )


# ---------- 2. Add artist ----------

@artists_bp.route("/add", methods=["POST"])
def add_artist():
    name = request.form.get("name", "").strip()

    if not name:
        flash("Artist name is required.", "error")
        return redirect(url_for("artists.artists"))

    conn = get_connection()

    try:
        cur = conn.cursor()

        cur.execute(
            "SELECT COALESCE(MAX(ArtistId), 0) + 1 FROM Artist"
        )
        next_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO Artist (ArtistId, Name) VALUES (%s, %s)",
            (next_id, name)
        )

        conn.commit()
        flash("Artist added successfully!", "ok")

    except mysql.connector.Error as exc:
        conn.rollback()
        flash(f"Could not add artist: {exc}", "error")

    finally:
        conn.close()

    return redirect(url_for("artists.artists"))


# ---------- 3. Update artist ----------

@artists_bp.route("/update/<int:artist_id>", methods=["POST"])
def update_artist(artist_id):
    name = request.form.get("name", "").strip()

    if not name:
        flash("Artist name cannot be empty.", "error")
        return redirect(url_for("artists.artists"))

    try:
        execute(
            "UPDATE Artist SET Name = %s WHERE ArtistId = %s",
            (name, artist_id)
        )
        flash("Artist updated successfully!", "ok")

    except mysql.connector.Error as exc:
        flash(f"Could not update artist: {exc}", "error")

    return redirect(url_for("artists.artists"))


# ---------- 4. Delete artist ----------

@artists_bp.route("/delete/<int:artist_id>", methods=["POST"])
def delete_artist(artist_id):
    try:
        albums = query(
            "SELECT AlbumId FROM Album WHERE ArtistId = %s",
            (artist_id,)
        )

        if albums:
            flash(
                "This artist has albums. Delete or reassign those albums first.",
                "error"
            )
        else:
            execute(
                "DELETE FROM Artist WHERE ArtistId = %s",
                (artist_id,)
            )
            flash("Artist deleted successfully!", "ok")

    except mysql.connector.Error as exc:
        flash(f"Could not delete artist: {exc}", "error")

    return redirect(url_for("artists.artists"))


# ---------- 5. Display and search albums ----------

@artists_bp.route("/albums")
def albums():
    search = request.args.get("q", "").strip()
    artist_id = request.args.get("artist_id", type=int)

    sql = """
        SELECT
            al.AlbumId,
            al.Title,
            al.ArtistId,
            ar.Name AS ArtistName,
            COUNT(t.TrackId) AS TrackCount
        FROM Album al
        JOIN Artist ar ON al.ArtistId = ar.ArtistId
        LEFT JOIN Track t ON al.AlbumId = t.AlbumId
        WHERE al.Title LIKE %s
    """

    params = [f"%{search}%"]

    if artist_id:
        sql += " AND al.ArtistId = %s"
        params.append(artist_id)

    sql += """
        GROUP BY al.AlbumId, al.Title, al.ArtistId, ar.Name
        ORDER BY ar.Name, al.Title
    """

    rows = query(sql, tuple(params))
    artist_list = query("SELECT ArtistId, Name FROM Artist ORDER BY Name")

    return render_template(
        "albums.html",
        albums=rows,
        artists=artist_list,
        search=search,
        selected_artist=artist_id
    )


# ---------- 6. Add album ----------

@artists_bp.route("/albums/add", methods=["POST"])
def add_album():
    title = request.form.get("title", "").strip()

    try:
        artist_id = int(request.form.get("artist_id", ""))

        if not title:
            raise ValueError

        artist = query(
            "SELECT ArtistId FROM Artist WHERE ArtistId = %s",
            (artist_id,)
        )

        if not artist:
            raise ValueError

        conn = get_connection()

        try:
            cur = conn.cursor()

            cur.execute(
                "SELECT COALESCE(MAX(AlbumId), 0) + 1 FROM Album"
            )
            next_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO Album (AlbumId, Title, ArtistId)
                VALUES (%s, %s, %s)
                """,
                (next_id, title, artist_id)
            )

            conn.commit()
            flash("Album added successfully!", "ok")

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    except (ValueError, TypeError):
        flash("Enter a valid album title and artist.", "error")

    except mysql.connector.Error as exc:
        flash(f"Could not add album: {exc}", "error")

    return redirect(url_for("artists.albums"))


# ---------- 7. Update album ----------

@artists_bp.route("/albums/update/<int:album_id>", methods=["POST"])
def update_album(album_id):
    title = request.form.get("title", "").strip()

    try:
        artist_id = int(request.form.get("artist_id", ""))

        if not title:
            raise ValueError

        execute(
            """
            UPDATE Album
            SET Title = %s, ArtistId = %s
            WHERE AlbumId = %s
            """,
            (title, artist_id, album_id)
        )

        flash("Album updated successfully!", "ok")

    except (ValueError, TypeError):
        flash("Enter a valid album title and artist.", "error")

    except mysql.connector.Error as exc:
        flash(f"Could not update album: {exc}", "error")

    return redirect(url_for("artists.albums"))


# ---------- 8. Delete album ----------

@artists_bp.route("/albums/delete/<int:album_id>", methods=["POST"])
def delete_album(album_id):
    try:
        tracks = query(
            "SELECT TrackId FROM Track WHERE AlbumId = %s LIMIT 1",
            (album_id,)
        )

        if tracks:
            flash(
                "This album contains tracks. Reassign or remove its tracks first.",
                "error"
            )
        else:
            execute(
                "DELETE FROM Album WHERE AlbumId = %s",
                (album_id,)
            )
            flash("Album deleted successfully!", "ok")

    except mysql.connector.Error as exc:
        flash(f"Could not delete album: {exc}", "error")

    return redirect(url_for("artists.albums"))
