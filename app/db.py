"""
db.py — Conexiones a las dos bases de datos del sistema.

PostgreSQL (VM-2): usa psycopg2 directamente para poder llamar
stored procedures con CALL y funciones con SELECT fn_...().
NO se usa SQLAlchemy porque el esquema ya existe en el DDL.

MongoDB (VM-3): usa pymongo para las colecciones semiestructuradas
de reportes extendidos y logs del sistema.
"""
import os
import psycopg2
import psycopg2.extras
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

# =============================================================================
# POSTGRESQL
# =============================================================================

def get_pg_connection():
    """
    Abre y devuelve una conexión psycopg2 a PostgreSQL (VM-2).
    El cursor usa RealDictCursor para devolver filas como diccionarios.
    Siempre cerrar con conn.close() en el bloque finally del llamador.
    """
    return psycopg2.connect(
        os.getenv("DATABASE_URL"),
        cursor_factory=psycopg2.extras.RealDictCursor
    )


def pg_query(sql: str, params: tuple = None) -> list[dict]:
    """
    Ejecuta un SELECT y devuelve todas las filas como lista de dicts.
    """
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def pg_execute(sql: str, params: tuple = None) -> None:
    """
    Ejecuta INSERT / UPDATE / DELETE / CALL con commit.
    Usar para stored procedures y DML.
    """
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def pg_call_function(sql: str, params: tuple = None):
    """
    Ejecuta un SELECT que llama a una función PostgreSQL y devuelve el
    primer valor escalar. Usado para fn_calcular_precision().
    """
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            conn.commit()
            return list(row.values())[0] if row else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# =============================================================================
# MONGODB
# =============================================================================

_mongo_client = None


def get_mongo_db():
    """
    Devuelve la base de datos MongoDB reutilizando el cliente (singleton).
    """
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(os.getenv("MONGO_URL"))
    return _mongo_client["dune_prescience"]
