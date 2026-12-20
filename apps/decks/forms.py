from flask_wtf import FlaskForm
from wtforms import BooleanField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


def _strip(value):
    return value.strip() if isinstance(value, str) else value


class DeckForm(FlaskForm):
    title = StringField(
        "Title", filters=[_strip], validators=[DataRequired(), Length(max=120)]
    )
    description = TextAreaField(
        "Description", filters=[_strip], validators=[Optional(), Length(max=2000)]
    )
    is_public = BooleanField("Public")


class CardForm(FlaskForm):
    front = TextAreaField(
        "Front", filters=[_strip], validators=[DataRequired(), Length(max=2000)]
    )
    back = TextAreaField(
        "Back", filters=[_strip], validators=[DataRequired(), Length(max=2000)]
    )
