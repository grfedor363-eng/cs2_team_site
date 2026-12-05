from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    FileField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, EqualTo, Length, NumberRange, Optional


class LoginForm(FlaskForm):
    username = StringField("Логин", validators=[DataRequired(), Length(max=64)])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запомнить меня")
    submit = SubmitField("Войти")


class MatchForm(FlaskForm):
    opponent = StringField("Соперник", validators=[DataRequired(), Length(max=120)])
    tournament = StringField("Турнир / лига", validators=[Optional(), Length(max=160)])
    start_at = DateTimeLocalField(
        "Дата и время начала",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
    )
    match_format = SelectField(
        "Формат",
        choices=[("BO1", "BO1"), ("BO3", "BO3"), ("BO5", "BO5")],
    )
    map_pool = StringField("Пул карт", validators=[Optional(), Length(max=255)])
    fastcup_url = StringField("Ссылка на Fastcup", validators=[Optional(), Length(max=500)])
    score = StringField("Счёт", validators=[Optional(), Length(max=32)])
    status = SelectField(
        "Статус",
        choices=[
            ("upcoming", "Предстоящий"),
            ("live", "Идёт"),
            ("ended", "Завершён"),
        ],
    )
    notes = TextAreaField("Заметки", validators=[Optional()])
    submit = SubmitField("Сохранить")


class PlayerForm(FlaskForm):
    nickname = StringField("Никнейм", validators=[DataRequired(), Length(max=80)])
    real_name = StringField("Имя", validators=[Optional(), Length(max=120)])
    role = StringField("Роль (IGL, AWP, ...) ", validators=[Optional(), Length(max=80)])
    avatar_url = StringField("Ссылка на аватар", validators=[Optional(), Length(max=500)])
    faceit_nickname = StringField("FACEIT ник", validators=[Optional(), Length(max=120)])
    faceit_id = StringField("FACEIT ID (необязательно)", validators=[Optional(), Length(max=64)])
    steam_url = StringField("Ссылка на Steam", validators=[Optional(), Length(max=500)])
    active = BooleanField("В составе", default=True)
    on_bench = BooleanField("На замене")
    sort_order = IntegerField("Порядок", default=0, validators=[NumberRange(min=0)])
    submit = SubmitField("Сохранить")


class GameMapForm(FlaskForm):
    name = StringField("Название карты", validators=[DataRequired(), Length(max=80)])
    slug = StringField("Слаг (латиницей)", validators=[DataRequired(), Length(max=80)])
    image = FileField("Подложка карты (PNG/JPG/SVG)")
    submit = SubmitField("Сохранить")


class TacticForm(FlaskForm):
    title = StringField("Название тактики", validators=[DataRequired(), Length(max=160)])
    map_id = SelectField("Карта", coerce=int, validators=[DataRequired()])
    side = SelectField("Сторона", choices=[("CT", "CT"), ("T", "T")])
    description = TextAreaField("Описание / тайминги", validators=[Optional()])
    submit = SubmitField("Создать и перейти к рисунку")


class UserForm(FlaskForm):
    username = StringField("Логин", validators=[DataRequired(), Length(max=64)])
    password = PasswordField("Пароль", validators=[DataRequired(), Length(min=6)])
    submit = SubmitField("Создать")


class PasswordForm(FlaskForm):
    current_password = PasswordField("Текущий пароль", validators=[DataRequired()])
    new_password = PasswordField("Новый пароль", validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField(
        "Повторите новый пароль",
        validators=[DataRequired(), EqualTo("new_password")],
    )
    submit = SubmitField("Сменить пароль")


class StatsForm(FlaskForm):
    elo = IntegerField("ELO", validators=[Optional(), NumberRange(min=0)])
    kd = FloatField("K/D", validators=[Optional(), NumberRange(min=0)])
    winrate = FloatField("Winrate, %", validators=[Optional(), NumberRange(min=0, max=100)])
    matches = IntegerField("Матчей", validators=[Optional(), NumberRange(min=0)])
    form_letters = StringField("Форма (например WWLWL)", validators=[Optional(), Length(max=100)])
    submit = SubmitField("Сохранить вручную")
