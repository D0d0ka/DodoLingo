"""WTForms with server-side validation."""
from __future__ import annotations

from dodo.web import WebForm
from wtforms import (
    BooleanField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional


class SettingsForm(WebForm):
    display_name = StringField("Display name", validators=[Optional(), Length(max=60)])
    bio = TextAreaField("Bio", validators=[Optional(), Length(max=280)])
    avatar = SelectField("Avatar", validators=[DataRequired()])
    mascot_style = SelectField("Mascot style", validators=[DataRequired()])
    frame = SelectField("Profile frame", validators=[DataRequired()])
    daily_goal_xp = SelectField(
        "Daily goal", coerce=int, choices=[(10, "Casual · 10 XP"), (20, "Regular · 20 XP"), (30, "Serious · 30 XP"), (50, "Intense · 50 XP")]
    )
    theme = SelectField("Theme", choices=[("light", "Light"), ("dark", "Dark")])
    sound_enabled = BooleanField("Play sound effects")
    public_profile = BooleanField("Show my profile on the leaderboard")
    submit = SubmitField("Save settings")
