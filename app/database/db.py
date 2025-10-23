import os
from flask import Flask, g
try:
    import psycopg2
    import psycopg2.extras
    from urllib.parse import quote_plus
    HAS_PG = True
except Exception:
    HAS_PG = False
    import sqlite3


    # Garantir que o Flask encontre os templates e arquivos estáticos
PACKAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TEMPLATE_FOLDER = os.path.join(PACKAGE_ROOT, 'views', 'templates')
STATIC_FOLDER = os.path.join(PACKAGE_ROOT, 'views', 'static')

app = Flask(__name__, template_folder=TEMPLATE_FOLDER, static_folder=STATIC_FOLDER)
app.config['SECRET_KEY'] = 'uma_chave_secreta'

if HAS_PG:
    # Configurações para PostgreSQL (mantidas)
    DB_USER = 'postgres'
    DB_PASSWORD = 'wcc@2023'
    DB_HOST = 'localhost'
    DB_NAME = 'farmacia_estoque_3a'
    DB_PORT = '5433'

    ENCODED_DB_PASSWORD = quote_plus(DB_PASSWORD)
    app.config['DATABASE_URL'] = f"postgresql://{DB_USER}:{ENCODED_DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

    def get_db():
        if 'db' not in g:
            g.db = psycopg2.connect(
                user=DB_USER,
                password=DB_PASSWORD,
                host=DB_HOST,
                port=DB_PORT,
                dbname=DB_NAME
            )
        return g.db

    def close_db(e=None):
        db = g.pop('db', None)
        if db is not None:
            db.close()

    def query_db(query, args=(), one=False):
        db = get_db()
        cur = db.cursor(cursor_factory=psycopg2.extras.DictCursor)
        cur.execute(query, args)
        rv = cur.fetchall()
        cur.close()
        return (rv[0] if rv else None) if one else rv

    def execute_db(query, args=()):
        db = get_db()
        cur = db.cursor()
        cur.execute(query, args)
        db.commit()
        last_id = None
        if cur.description:
            row = cur.fetchone()
            if row:
                last_id = row[0]
        cur.close()
        return last_id
else:
    # Fallback para sqlite3 em memória — útil para desenvolvimento sem dependências externas
    def get_db():
        if 'db' not in g:
            g.db = sqlite3.connect(':memory:')
            g.db.row_factory = sqlite3.Row
        return g.db

    def close_db(e=None):
        db = g.pop('db', None)
        if db is not None:
            db.close()

    def query_db(query, args=(), one=False):
        db = get_db()
        cur = db.cursor()
        cur.execute(query.replace('%s', '?'), args)
        rows = cur.fetchall()
        cur.close()
        if one:
            return dict(rows[0]) if rows else None
        return [dict(r) for r in rows]

    def execute_db(query, args=()):
        db = get_db()
        cur = db.cursor()
        cur.execute(query.replace('%s', '?'), args)
        db.commit()
        lastrowid = cur.lastrowid
        cur.close()
        return lastrowid


    def init_db_from_file(path):
        """Lê um arquivo SQL e executa os statements no banco atual.

        Suporta PostgreSQL (executa o SQL como-is) e SQLite (divide por ';').
        """
        with open(path, 'r', encoding='utf-8') as f:
            sql = f.read()

        db = get_db()
        cur = db.cursor()
        try:
            if HAS_PG:
                # psycopg2 pode executar o arquivo inteiro
                cur.execute(sql)
            else:
                # sqlite: executar statements separados por ';'
                for stmt in sql.split(';'):
                    stmt = stmt.strip()
                    if not stmt:
                        continue
                    cur.execute(stmt)
            db.commit()
        finally:
            cur.close()


    def init_db():
        """Localiza o arquivo create_tables.sql e inicializa o DB."""
        pkg_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        sql_path = os.path.join(pkg_root, 'database', 'create_tables.sql')
        if not os.path.exists(sql_path):
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
        init_db_from_file(sql_path)


    if __name__ == '__main__':
        import sys
        if '--init-db' in sys.argv:
            try:
                init_db()
                print('Banco inicializado com sucesso')
            except Exception as e:
                print('Erro ao inicializar banco:', e)
        else:
            print('Uso: python -m app.database.db --init-db')


# Detecção dinâmica de nome da coluna de id da tabela usuarios
_USER_ID_COL = None

def get_user_id_col():
    """Retorna o nome da coluna de id da tabela `usuarios` (por exemplo 'id_usuario' ou 'id').

    O resultado é cacheado para chamadas subsequentes.
    """
    global _USER_ID_COL
    if _USER_ID_COL:
        return _USER_ID_COL

    db = get_db()
    cur = db.cursor()
    try:
        if HAS_PG:
            # Postgres: consultar information_schema
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='usuarios' AND column_name IN ('id_usuario','id') LIMIT 1")
            row = cur.fetchone()
            if row:
                _USER_ID_COL = row[0]
        else:
            # SQLite: PRAGMA table_info
            cur.execute("PRAGMA table_info('usuarios')")
            cols = [r[1] for r in cur.fetchall()]
            for c in ('id_usuario', 'id'):
                if c in cols:
                    _USER_ID_COL = c
                    break
    except Exception:
        _USER_ID_COL = None
    finally:
        try:
            cur.close()
        except Exception:
            pass

    if not _USER_ID_COL:
        # fallback seguro
        _USER_ID_COL = 'id_usuario'
    return _USER_ID_COL


def users_has_column(column_name: str) -> bool:
    """Verifica se a tabela `usuarios` possui a coluna especificada."""
    db = get_db()
    cur = db.cursor()
    try:
        if HAS_PG:
            cur.execute("SELECT 1 FROM information_schema.columns WHERE table_name='usuarios' AND column_name=%s LIMIT 1", (column_name,))
            return cur.fetchone() is not None
        else:
            cur.execute("PRAGMA table_info('usuarios')")
            cols = [r[1] for r in cur.fetchall()]
            return column_name in cols
    except Exception:
        return False
    finally:
        try:
            cur.close()
        except Exception:
            pass


def get_nivel_acesso_default():
    """Tenta extrair um valor válido para `nivel_acesso` a partir da restrição CHECK definida na tabela `usuarios`.

    Retorna um inteiro válido. Se não for possível descobrir, retorna 1 como fallback.
    """
    db = get_db()
    cur = db.cursor()
    try:
        if HAS_PG:
            # Recupera a definição das constraints do tipo CHECK para a tabela usuarios
            cur.execute("SELECT pg_get_constraintdef(c.oid) AS def FROM pg_constraint c JOIN pg_class t ON c.conrelid = t.oid WHERE t.relname='usuarios' AND c.contype='c'")
            rows = cur.fetchall()
            for row in rows:
                if not row:
                    continue
                # row may be a tuple-like from psycopg2
                def_text = row[0] if isinstance(row, (list, tuple)) else row
                if not def_text:
                    continue
                # tenta padrões: IN (1,2,3) ou = ANY (ARRAY[1,2]) ou >= N ou <= N
                txt = str(def_text)
                # procurar IN (...) com números
                import re
                m = re.search(r"IN\s*\(([^)]+)\)", txt)
                if m:
                    vals = re.findall(r"-?\d+", m.group(1))
                    if vals:
                        return int(vals[0])
                # procurar ARRAY[...] pattern
                m = re.search(r"ARRAY\[([^]]+)\]", txt)
                if m:
                    vals = re.findall(r"-?\d+", m.group(1))
                    if vals:
                        return int(vals[0])
                # procurar operadores >= or >
                m = re.search(r"nivel_acesso\s*>=\s*(\d+)", txt)
                if m:
                    return int(m.group(1))
                m = re.search(r"nivel_acesso\s*>\s*(\d+)", txt)
                if m:
                    return int(m.group(1)) + 1
                m = re.search(r"nivel_acesso\s*<=\s*(\d+)", txt)
                if m:
                    return int(m.group(1))
                m = re.search(r"nivel_acesso\s*=\s*(\d+)", txt)
                if m:
                    return int(m.group(1))
        else:
            # sqlite: não temos fácil acesso às definições; fallback
            return 1
    except Exception:
        return 1
    finally:
        try:
            cur.close()
        except Exception:
            pass

    return 1
