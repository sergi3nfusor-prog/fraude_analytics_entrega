from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField
from wtforms.validators import InputRequired, Length


class LoginForm(FlaskForm):
    username = StringField("Usuario", validators=[InputRequired(), Length(max=80)])
    password = PasswordField("Contraseña", validators=[InputRequired()])
    recordar = BooleanField("Recordar sesión")
