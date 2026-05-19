"""
personaje_routes.py — CRUD de personajes y llamada al stored procedure
sp_registrar_accion_personaje que aplica efectos según el tipo de personaje.

Este es el endpoint más importante del sistema: demuestra que el backend
invoca lógica real de PostgreSQL (SP + triggers en cadena).
"""
from flask import Blueprint, request
from app.db import pg_query, pg_execute
from app.utils.response import ok, error, not_found
import psycopg2

personaje_bp = Blueprint("personajes", __name__)


# ============================================================
# GET /api/personajes — listar con tipo y casa
# ============================================================
@personaje_bp.route("/personajes", methods=["GET"])
def listar_personajes():
    rows = pg_query("""
        SELECT
            p.id, p.nombre, p.estado, p.fecha_nacimiento,
            c.nombre  AS casa,
            tp.nombre AS tipo_personaje
        FROM personaje p
        JOIN casa          c  ON c.id  = p.casa_id
        JOIN tipo_personaje tp ON tp.id = p.tipo_personaje_id
        ORDER BY c.nombre, p.nombre
    """)
    return ok(rows)


# ============================================================
# GET /api/personajes/<id>
# ============================================================
@personaje_bp.route("/personajes/<int:per_id>", methods=["GET"])
def obtener_personaje(per_id):
    rows = pg_query("""
        SELECT p.*, c.nombre AS casa, tp.nombre AS tipo_personaje
        FROM personaje p
        JOIN casa          c  ON c.id  = p.casa_id
        JOIN tipo_personaje tp ON tp.id = p.tipo_personaje_id
        WHERE p.id = %s
    """, (per_id,))
    if not rows:
        return not_found("Personaje")
    return ok(rows[0])


# ============================================================
# POST /api/personajes — crear personaje
# ============================================================
@personaje_bp.route("/personajes", methods=["POST"])
def crear_personaje():
    data = request.get_json() or {}
    nombre    = data.get("nombre", "").strip()
    casa_id   = data.get("casa_id")
    tipo_id   = data.get("tipo_personaje_id")
    estado    = data.get("estado", "Vivo")
    fnac      = data.get("fecha_nacimiento")

    if not nombre:           return error("'nombre' es obligatorio")
    if not casa_id:          return error("'casa_id' es obligatorio")
    if not tipo_id:          return error("'tipo_personaje_id' es obligatorio")
    if estado not in ("Vivo", "Muerto", "Desaparecido", "Desconocido"):
        return error("'estado' inválido")

    # Verificar que casa y tipo existen
    if not pg_query("SELECT 1 FROM casa WHERE id = %s", (casa_id,)):
        return error(f"Casa ID {casa_id} no existe")
    if not pg_query("SELECT 1 FROM tipo_personaje WHERE id = %s", (tipo_id,)):
        return error(f"tipo_personaje_id {tipo_id} no existe")

    rows = pg_query("""
        INSERT INTO personaje (nombre, casa_id, tipo_personaje_id, estado, fecha_nacimiento)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
    """, (nombre, int(casa_id), int(tipo_id), estado, fnac))
    return ok(rows[0], 201)


# ============================================================
# POST /api/personajes/<id>/accion
# Llama al stored procedure sp_registrar_accion_personaje.
#
# El SP:
#  - Registra un reporte_inteligencia
#  - Aplica efectos según el tipo de personaje:
#      Mentat        → +5  poder_politico a su Casa
#      Bene Gesserit → +10 poder_politico a su Casa
#      Sardaukar     → INSERT en ejercito *1.30 (dispara trg_militarizacion)
#      Fremen        → +10 nivel_desconfianza al enemigo principal
# ============================================================
@personaje_bp.route("/personajes/<int:per_id>/accion", methods=["POST"])
def registrar_accion(per_id):
    # Verificar que el personaje existe y obtener su info
    per = pg_query("""
        SELECT p.*, tp.nombre AS tipo FROM personaje p
        JOIN tipo_personaje tp ON tp.id = p.tipo_personaje_id
        WHERE p.id = %s
    """, (per_id,))
    if not per:
        return not_found("Personaje")

    data             = request.get_json() or {}
    descripcion      = data.get("descripcion", "").strip()
    nivel_confianza  = data.get("nivel_confianza")

    if not descripcion:
        return error("'descripcion' es obligatoria")
    if nivel_confianza is None or not (1 <= int(nivel_confianza) <= 10):
        return error("'nivel_confianza' debe estar entre 1 y 10")

    # Snapshot del estado de la casa ANTES del SP
    casa_antes = pg_query(
        "SELECT poder_politico, nivel_desconfianza FROM casa WHERE id = %s",
        (per[0]["casa_id"],)
    )[0]

    try:
        # ── LLAMADA AL STORED PROCEDURE ────────────────────────
        pg_execute(
            "CALL sp_registrar_accion_personaje(%s, %s, %s)",
            (per_id, descripcion, int(nivel_confianza))
        )
    except psycopg2.Error as e:
        return error(f"Error en sp_registrar_accion_personaje: {e.pgerror or str(e)}", 422)

    # Snapshot DESPUÉS del SP para mostrar los efectos
    casa_despues = pg_query(
        "SELECT poder_politico, nivel_desconfianza FROM casa WHERE id = %s",
        (per[0]["casa_id"],)
    )[0]

    # Reporte generado por el SP
    reporte = pg_query("""
        SELECT * FROM reporte_inteligencia
        WHERE personaje_id = %s
        ORDER BY fecha DESC, id DESC LIMIT 1
    """, (per_id,))

    return ok({
        "mensaje": f"Acción del {per[0]['tipo']} '{per[0]['nombre']}' registrada exitosamente.",
        "personaje": {
            "id":   per[0]["id"],
            "nombre": per[0]["nombre"],
            "tipo": per[0]["tipo"]
        },
        "efectos_aplicados": {
            "poder_politico_antes":      casa_antes["poder_politico"],
            "poder_politico_despues":    casa_despues["poder_politico"],
            "desconfianza_antes":        casa_antes["nivel_desconfianza"],
            "desconfianza_despues":      casa_despues["nivel_desconfianza"],
        },
        "reporte_generado": reporte[0] if reporte else None
    }, 201)


# ============================================================
# GET /api/tipos-personaje — catálogo
# ============================================================
@personaje_bp.route("/tipos-personaje", methods=["GET"])
def listar_tipos():
    rows = pg_query("SELECT * FROM tipo_personaje ORDER BY nombre")
    return ok(rows)
