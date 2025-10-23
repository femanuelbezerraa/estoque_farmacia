from app.database.db import query_db, execute_db, get_user_id_col
from app.database.db import users_has_column, get_nivel_acesso_default

class Usuario:
    @staticmethod
    def buscar_por_email(email):
        return query_db('SELECT * FROM usuarios WHERE email=%s', (email,), one=True)

    @staticmethod
    def buscar_por_id(usuario_id):
        id_col = get_user_id_col()
        query = f'SELECT * FROM usuarios WHERE {id_col}=%s'
        return query_db(query, (usuario_id,), one=True)

    @staticmethod
    def criar(nome, email, senha_hash):
        id_col = get_user_id_col()
        # Alguns DBs retornam a coluna como id ou id_usuario
        if users_has_column('nivel_acesso'):
            # Inserir um valor default para nivel_acesso baseado na constraint (se possível)
            nivel_default = get_nivel_acesso_default()
            return execute_db(f'INSERT INTO usuarios (nome, email, senha, nivel_acesso) VALUES (%s,%s,%s,%s) RETURNING {id_col}', 
                       (nome, email, senha_hash, nivel_default))
        else:
            return execute_db(f'INSERT INTO usuarios (nome, email, senha) VALUES (%s,%s,%s) RETURNING {id_col}', 
                       (nome, email, senha_hash))
