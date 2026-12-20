from datetime import datetime, timedelta, timezone

from core.extensions import db
from core.mixins import TimestampMixin


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Deck(TimestampMixin, db.Model):
    __tablename__ = "decks"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    is_public = db.Column(db.Boolean, default=False, nullable=False)

    owner = db.relationship("User", backref="decks")
    cards = db.relationship(
        "Card",
        back_populates="deck",
        cascade="all, delete-orphan",
        order_by="Card.position",
    )


class Card(TimestampMixin, db.Model):
    __tablename__ = "cards"

    id = db.Column(db.Integer, primary_key=True)
    deck_id = db.Column(db.ForeignKey("decks.id"), nullable=False, index=True)
    front = db.Column(db.Text, nullable=False)
    back = db.Column(db.Text, nullable=False)
    position = db.Column(db.Integer, default=0, nullable=False)

    deck = db.relationship("Deck", back_populates="cards")
    progress = db.relationship("CardProgress", cascade="all, delete-orphan")


class CardProgress(db.Model):
    __tablename__ = "card_progress"
    __table_args__ = (db.UniqueConstraint("user_id", "card_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    card_id = db.Column(db.ForeignKey("cards.id"), nullable=False, index=True)
    ease = db.Column(db.Float, default=2.5, nullable=False)
    interval_days = db.Column(db.Integer, default=0, nullable=False)
    reps = db.Column(db.Integer, default=0, nullable=False)
    due_at = db.Column(
        db.DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    def review(self, quality: int) -> None:
        """quality: 0 (forgot) .. 5 (perfect), simplified SM-2."""
        if quality < 3:
            self.reps, self.interval_days = 0, 1
        else:
            self.reps += 1
            if self.reps == 1:
                self.interval_days = 1
            elif self.reps == 2:
                self.interval_days = 6
            else:
                self.interval_days = round(self.interval_days * self.ease)
            self.ease = max(
                1.3, self.ease + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
            )
        self.due_at = utcnow() + timedelta(days=self.interval_days)
