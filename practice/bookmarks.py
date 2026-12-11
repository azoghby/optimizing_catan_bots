"""Pointers into the existing saved game log. Move numbers are one-based."""
from flask import Blueprint, abort, jsonify, request
from sqlalchemy.dialects.sqlite import insert

from catanatron.web.models import StoredGame, db

routes = Blueprint("practice", __name__)


class Bookmark(db.Model):
    __tablename__ = "practice_bookmarks"
    game_id = db.Column(db.String(64), primary_key=True)
    move = db.Column(db.Integer, primary_key=True)
    note = db.Column(db.Text, nullable=False, server_default="")


def upgrade_bookmarks():
    # SQLite's create_all leaves existing tables untouched.
    with db.engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        columns = connection.exec_driver_sql("PRAGMA table_info(practice_bookmarks)")
        if "note" not in {row[1] for row in columns}:
            connection.exec_driver_sql("ALTER TABLE practice_bookmarks ADD COLUMN note TEXT NOT NULL DEFAULT ''")


@routes.get("/api/games/<game_id>/bookmarks")
def list_bookmarks(game_id):
    if db.session.get(StoredGame, game_id) is None:
        abort(404)
    rows = Bookmark.query.filter_by(game_id=game_id).order_by(Bookmark.move).all()
    if request.args.get("include") == "notes":
        return jsonify([{"move": row.move, "note": row.note} for row in rows])
    return jsonify([row.move for row in rows])


@routes.put("/api/games/<game_id>/bookmarks/<int:move>")
def bookmark(game_id, move):
    game = db.session.get(StoredGame, game_id)
    if game is None or not game.base_index < move <= game.head_index:
        abort(404)
    db.session.execute(insert(Bookmark).values(game_id=game_id, move=move).on_conflict_do_nothing())
    db.session.commit()
    return "", 204

@routes.put("/api/games/<game_id>/bookmarks/<int:move>/note")
def save_note(game_id, move):
    mark = db.session.get(Bookmark, (game_id, move))
    if mark is None:
        abort(404)
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("note"), str):
        abort(400)
    mark.note = body["note"]
    db.session.commit()
    return "", 204
