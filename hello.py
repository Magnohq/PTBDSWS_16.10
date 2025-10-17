import os
import sys
from threading import Thread
from flask import Flask, render_template, session, redirect, url_for
from flask_bootstrap import Bootstrap
from flask_moment import Moment
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, BooleanField
from wtforms.validators import DataRequired
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_mail import Mail, Message

import requests
from datetime import datetime

basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hard to guess string'
app.config['SQLALCHEMY_DATABASE_URI'] =\
    'sqlite:///' + os.path.join(basedir, 'data.sqlite')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.config['API_KEY'] = os.environ.get('API_KEY')
app.config['API_URL'] = os.environ.get('API_URL')
app.config['API_FROM'] = os.environ.get('API_FROM')
app.config['FLASKY_ADMIN'] = os.environ.get('FLASKY_ADMIN')

app.config['FLASKY_MAIL_SUBJECT_PREFIX'] = '[Cadastro Aluno]'

bootstrap = Bootstrap(app)
moment = Moment(app)
db = SQLAlchemy(app)
migrate = Migrate(app, db)
mail = Mail(app)


class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True)
    users = db.relationship('User', backref='role', lazy='dynamic')

    def __repr__(self):
        return '<Role %r>' % self.name


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))

    def __repr__(self):
        return '<User %r>' % self.username

def send_simple_message(to, subject, body_text):
    print(f"Iniciando envio para: {to}", flush=True)

    if not all([app.config['API_URL'], app.config['API_KEY'], app.config['API_FROM']]):
        print("Erro: Variáveis de ambiente da API de e-mail não configuradas.", flush=True)
        return None

    try:
        response = requests.post(
            app.config['API_URL'],
            auth=("api", app.config['API_KEY']),
            data={"from": app.config['API_FROM'],
                  "to": to,
                  "subject": f"{app.config['FLASKY_MAIL_SUBJECT_PREFIX']} {subject}",
                  "text": body_text}
        )
        print(f"Resposta da API Mailgun: {response.status_code} - {response.text}", flush=True)
        return response
    except requests.exceptions.RequestException as e:
        print(f"Erro ao tentar enviar e-mail: {e}", flush=True)
        return None

class NameForm(FlaskForm):
    name = StringField('Qual é o seu nome de usuário?', validators=[DataRequired()])
    send_email = BooleanField('Deseja enviar e-mail para flaskaulasweb@zohomail.com?')
    submit = SubmitField('Cadastrar')


@app.shell_context_processor
def make_shell_context():
    return dict(db=db, User=User, Role=Role)


@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_server_error(e):
    return render_template('500.html'), 500


@app.route('/', methods=['GET', 'POST'])
def index():
    form = NameForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.name.data).first()
        if user is None:
            user = User(username=form.name.data)
            db.session.add(user)
            db.session.commit()
            session['known'] = False

            email_body = (f"Um novo usuário foi cadastrado no sistema.\n\n"
                          f"Nome do Aluno: Henrique Magno\n"
                          f"Prontuário: PT3031969\n"
                          f"Usuário Cadastrado: {user.username}")

            if app.config['FLASKY_ADMIN']:
                print(f"Enviando e-mail para o administrador: {app.config['FLASKY_ADMIN']}", flush=True)
                send_simple_message(app.config['FLASKY_ADMIN'], 'Novo Usuário Cadastrado', email_body)
            else:
                print("FLASKY_ADMIN não configurado. E-mail para o administrador não enviado.", flush=True)

            if form.send_email.data:
                print("Enviando e-mail para o instrutor: flaskaulasweb@zohomail.com", flush=True)
                send_simple_message('flaskaulasweb@zohomail.com', 'Novo Aluno Cadastrado', email_body)

        else:
            session['known'] = True
        session['name'] = form.name.data
        return redirect(url_for('index'))
    return render_template('index.html', form=form, name=session.get('name'),
                           known=session.get('known', False))