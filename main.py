from app import app
# importa rotas para registro automático
from app.routes import rota_user, rota_produto, rota_mov

if __name__ == '__main__':
    app.run(debug=True)