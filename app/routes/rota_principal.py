from flask import redirect, url_for
from app import app
from app.controller import controle_user

@app.route('/principal')
def tela_principal():
    return controle_user.tela_principal()