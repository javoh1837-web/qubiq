from flask import Blueprint, render_template

bp = Blueprint("decks", __name__, url_prefix="/decks", template_folder="templates")


@bp.get("/")
def index():
    return render_template("decks/index.html")
