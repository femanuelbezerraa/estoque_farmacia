"""Pacote app: expõe a instância Flask e registra rotas.

O projeto guarda a criação do app em `app.database.db`.
Aqui apenas reexportamos a instância e importamos as rotas
para que sejam registradas quando `import app` for executado.
"""

from .database.db import app

# Importa rotas para registro automático
from .routes import rota_user, rota_produto, rota_mov
