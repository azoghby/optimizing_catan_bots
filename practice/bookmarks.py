"""Pointers into the existing saved game log. Move numbers are one-based."""
from flask import Blueprint, abort, jsonify
from sqlalchemy.dialects.sqlite import insert

from catanatron.web.models import StoredGame, db

routes = Blueprint("practice", __name__)


class Bookmark(db.Model):
    __tablename__ = "practice_bookmarks"
    game_id = db.Column(db.String(64), primary_key=True)
    move = db.Column(db.Integer, primary_key=True)


@routes.get("/api/games/<game_id>/bookmarks")
def list_bookmarks(game_id):
    if db.session.get(StoredGame, game_id) is None:
        abort(404)
    rows = Bookmark.query.filter_by(game_id=game_id).order_by(Bookmark.move).all()
    return jsonify([row.move for row in rows])


@routes.put("/api/games/<game_id>/bookmarks/<int:move>")
def bookmark(game_id, move):
    game = db.session.get(StoredGame, game_id)
    if game is None or not game.base_index < move <= game.head_index:
        abort(404)
    db.session.execute(insert(Bookmark).values(game_id=game_id, move=move).on_conflict_do_nothing())
    db.session.commit()
    return "", 204
