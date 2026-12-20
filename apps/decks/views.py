import json

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)
from flask_login import current_user, login_required

from core.extensions import db

from .forms import CardForm, DeckForm, ImportForm
from .models import Card, CardProgress, Deck, utcnow

MAX_IMPORT_BYTES = 512 * 1024
MAX_IMPORT_CARDS = 1000
MAX_FIELD_LEN = 2000


def _parse_cards(raw: bytes):
    """Validate an uploaded JSON file; return [(front, back), ...] or raise ValueError."""
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError("File is too large (max 512 KB).")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError):  # bad UTF-8, bad JSON, absurd nesting
        raise ValueError("That file isn't valid UTF-8 JSON.") from None

    if isinstance(data, dict):
        data = data.get("cards")
    if not isinstance(data, list) or not data:
        raise ValueError('Expected a non-empty list of cards, or {"cards": [...]}.')
    if len(data) > MAX_IMPORT_CARDS:
        raise ValueError(f"Too many cards (max {MAX_IMPORT_CARDS} per import).")

    cards = []
    for i, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Card {i}: must be an object with 'front' and 'back'.")
        front, back = item.get("front"), item.get("back")
        if not isinstance(front, str) or not isinstance(back, str):
            raise ValueError(f"Card {i}: 'front' and 'back' must both be text.")
        front, back = front.strip(), back.strip()
        if not front or not back:
            raise ValueError(f"Card {i}: 'front' and 'back' can't be empty.")
        if len(front) > MAX_FIELD_LEN or len(back) > MAX_FIELD_LEN:
            raise ValueError(
                f"Card {i}: text is longer than {MAX_FIELD_LEN} characters."
            )
        cards.append((front, back))
    return cards


GRADES = {"again": 1, "hard": 3, "good": 4, "easy": 5}


def _due_cards_stmt(deck, user):
    """Cards never studied, or whose due date has passed, for this user."""
    return (
        db.select(Card)
        .outerjoin(
            CardProgress,
            db.and_(CardProgress.card_id == Card.id, CardProgress.user_id == user.id),
        )
        .where(Card.deck_id == deck.id)
        .where(db.or_(CardProgress.id.is_(None), CardProgress.due_at <= utcnow()))
        .order_by(CardProgress.id.is_(None).desc(), CardProgress.due_at, Card.position)
    )


bp = Blueprint("decks", __name__, url_prefix="/decks", template_folder="templates")


def _get_deck(deck_id):
    """Load a deck only if the current user owns it; otherwise 404."""
    deck = db.session.execute(
        db.select(Deck).filter_by(id=deck_id, owner_id=current_user.id)
    ).scalar_one_or_none()
    if deck is None:
        abort(404)
    return deck


def _get_card(deck_id, card_id):
    deck = _get_deck(deck_id)
    card = db.session.execute(
        db.select(Card).filter_by(id=card_id, deck_id=deck.id)
    ).scalar_one_or_none()
    if card is None:
        abort(404)
    return deck, card


@bp.get("/")
@login_required
def index():
    decks = (
        db.session.execute(
            db.select(Deck).filter_by(owner_id=current_user.id).order_by(Deck.title)
        )
        .scalars()
        .all()
    )
    return render_template("decks/index.html", decks=decks)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    form = DeckForm()
    if form.validate_on_submit():
        deck = Deck(owner_id=current_user.id)
        form.populate_obj(deck)
        db.session.add(deck)
        db.session.commit()
        flash("Deck created.", "success")
        return redirect(url_for("decks.detail", deck_id=deck.id))
    return render_template("decks/form.html", form=form, heading="New deck")


@bp.get("/<int:deck_id>")
@login_required
def detail(deck_id):
    return render_template("decks/detail.html", deck=_get_deck(deck_id))


@bp.route("/<int:deck_id>/edit", methods=["GET", "POST"])
@login_required
def edit(deck_id):
    deck = _get_deck(deck_id)
    form = DeckForm(obj=deck)
    if form.validate_on_submit():
        form.populate_obj(deck)
        db.session.commit()
        flash("Deck updated.", "success")
        return redirect(url_for("decks.detail", deck_id=deck.id))
    return render_template("decks/form.html", form=form, heading="Edit deck")


@bp.post("/<int:deck_id>/delete")
@login_required
def delete(deck_id):
    deck = _get_deck(deck_id)
    db.session.delete(deck)
    db.session.commit()
    flash("Deck deleted.", "success")
    return redirect(url_for("decks.index"))


@bp.route("/<int:deck_id>/cards/new", methods=["GET", "POST"])
@login_required
def card_new(deck_id):
    deck = _get_deck(deck_id)
    form = CardForm()
    if form.validate_on_submit():
        last = db.session.scalar(
            db.select(db.func.max(Card.position)).where(Card.deck_id == deck.id)
        )
        card = Card(deck_id=deck.id, position=(last or 0) + 1)
        form.populate_obj(card)
        db.session.add(card)
        db.session.commit()
        flash("Card added.", "success")
        return redirect(url_for("decks.detail", deck_id=deck.id))
    return render_template(
        "decks/card_form.html", form=form, deck=deck, heading="Add card"
    )


@bp.route("/<int:deck_id>/cards/<int:card_id>/edit", methods=["GET", "POST"])
@login_required
def card_edit(deck_id, card_id):
    deck, card = _get_card(deck_id, card_id)
    form = CardForm(obj=card)
    if form.validate_on_submit():
        form.populate_obj(card)
        db.session.commit()
        flash("Card updated.", "success")
        return redirect(url_for("decks.detail", deck_id=deck.id))
    return render_template(
        "decks/card_form.html", form=form, deck=deck, heading="Edit card"
    )


@bp.post("/<int:deck_id>/cards/<int:card_id>/delete")
@login_required
def card_delete(deck_id, card_id):
    deck, card = _get_card(deck_id, card_id)
    db.session.delete(card)
    db.session.commit()
    flash("Card deleted.", "success")
    return redirect(url_for("decks.detail", deck_id=deck.id))


@bp.get("/<int:deck_id>/study")
@login_required
def study(deck_id):
    deck = _get_deck(deck_id)
    stmt = _due_cards_stmt(deck, current_user)
    card = db.session.scalars(stmt.limit(1)).first()
    due_count = db.session.scalar(
        db.select(db.func.count()).select_from(stmt.subquery())
    )
    return render_template(
        "decks/study.html", deck=deck, card=card, due_count=due_count
    )


@bp.post("/<int:deck_id>/cards/<int:card_id>/review")
@login_required
def card_review(deck_id, card_id):
    deck, card = _get_card(deck_id, card_id)
    grade = request.form.get("grade")
    if grade not in GRADES:
        abort(400)

    progress = db.session.execute(
        db.select(CardProgress).filter_by(user_id=current_user.id, card_id=card.id)
    ).scalar_one_or_none()
    if progress is None:
        # Set defaults explicitly: column defaults only apply at flush,
        # but review() reads these values before that.
        progress = CardProgress(
            user_id=current_user.id,
            card_id=card.id,
            ease=2.5,
            interval_days=0,
            reps=0,
            due_at=utcnow(),
        )
        db.session.add(progress)
    progress.review(GRADES[grade])
    db.session.commit()
    return redirect(url_for("decks.study", deck_id=deck.id))


@bp.route("/<int:deck_id>/import", methods=["GET", "POST"])
@login_required
def card_import(deck_id):
    deck = _get_deck(deck_id)
    form = ImportForm()
    if form.validate_on_submit():
        raw = form.file.data.stream.read(MAX_IMPORT_BYTES + 1)
        try:
            cards = _parse_cards(raw)
        except ValueError as exc:
            flash(str(exc), "error")
        else:
            last = (
                db.session.scalar(
                    db.select(db.func.max(Card.position)).where(Card.deck_id == deck.id)
                )
                or 0
            )
            db.session.add_all(
                Card(deck_id=deck.id, front=front, back=back, position=last + i)
                for i, (front, back) in enumerate(cards, 1)
            )
            db.session.commit()
            flash(
                f"Imported {len(cards)} card{'s' if len(cards) != 1 else ''}.",
                "success",
            )
            return redirect(url_for("decks.detail", deck_id=deck.id))
    return render_template("decks/import.html", form=form, deck=deck)
