"""
casa_routes.py — CRUD sobre la tabla 'casa' del esquema PostgreSQL real.

La tabla 'casa' tiene: id, nombre, poder_politico, nivel_desconfianza,
descripcion, activa, fecha_registro.
NO tiene cantidad_especia ni tropas_militares — esos datos viven en
las tablas 'produccion' y 'ejercito'.
"""
from flask import Blueprint, request
from app.db import pg_query, pg_execute
from app.utils.response import ok, error, not_found

casa_bp = Blueprint("casas", __name__)


def _casa_o_404(casa_id: int):
    rows = pg_query("SELECT * FROM casa WHERE id = %s", (casa_id,))
    return rows[0] if rows else None


# ============================================================
# GET /api/casas — listar todas
# ============================================================
@casa_bp.route("/casas", methods=["GET"])
def listar_casas():
    casas = pg_query("""
        SELECT
            c.id,
            c.nombre,
            c.poder_politico,
            c.nivel_desconfianza,
            c.descripcion,
            c.activa,
            c.fecha_registro,
            -- último snapshot del ejército
            (SELECT cantidad FROM ejercito
             WHERE casa_id = c.id ORDER BY fecha DESC LIMIT 1) AS tropas_actuales,
            -- total de especia producida
            (SELECT COALESCE(SUM(p.cantidad), 0)
             FROM produccion p WHERE p.casa_id = c.id AND p.recurso_id = 1) AS total_especia
        FROM casa c
        ORDER BY c.poder_politico DESC
    """)
    return ok(casas)


# ============================================================
# GET /api/casas/<id> — detalle de una casa
# ============================================================
@casa_bp.route("/casas/<int:casa_id>", methods=["GET"])
def obtener_casa(casa_id):
    rows = pg_query("""
        SELECT
            c.*,
            (SELECT cantidad FROM ejercito
             WHERE casa_id = c.id ORDER BY fecha DESC LIMIT 1) AS tropas_actuales,
            (SELECT COALESCE(SUM(p.cantidad), 0)
             FROM produccion p WHERE p.casa_id = c.id AND p.recurso_id = 1) AS total_especia
        FROM casa c
        WHERE c.id = %s
    """, (casa_id,))
    if not rows:
        return not_found("Casa")
    return ok(rows[0])


# ============================================================
# POST /api/casas — crear nueva casa
# ============================================================
@casa_bp.route("/casas", methods=["POST"])
def crear_casa():
    data = request.get_json()
    if not data:
        return error("JSON inválido")

    nombre = data.get("nombre", "").strip()
    poder  = data.get("poder_politico")
    desc   = data.get("descripcion", "")

    if not nombre:
        return error("El campo 'nombre' es obligatorio")
    if poder is None or not (0 <= int(poder) <= 100):
        return error("'poder_politico' debe estar entre 0 y 100")

    rows = pg_query("""
        INSERT INTO casa (nombre, poder_politico, descripcion)
        VALUES (%s, %s, %s)
        RETURNING *
    """, (nombre, int(poder), desc))
    return ok(rows[0], 201)


# ============================================================
# PUT /api/casas/<id> — actualizar casa
# ============================================================
@casa_bp.route("/casas/<int:casa_id>", methods=["PUT"])
def actualizar_casa(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")

    data = request.get_json() or {}
    nombre = data.get("nombre", "").strip()
    poder  = data.get("poder_politico")
    desc   = data.get("descripcion")
    activa = data.get("activa")

    sets, params = [], []
    if nombre:
        sets.append("nombre = %s");         params.append(nombre)
    if poder is not None:
        if not (0 <= int(poder) <= 100):
            return error("'poder_politico' debe estar entre 0 y 100")
        sets.append("poder_politico = %s"); params.append(int(poder))
    if desc is not None:
        sets.append("descripcion = %s");    params.append(desc)
    if activa is not None:
        sets.append("activa = %s");         params.append(bool(activa))

    if not sets:
        return error("No se enviaron campos a actualizar")

    params.append(casa_id)
    rows = pg_query(
        f"UPDATE casa SET {', '.join(sets)} WHERE id = %s RETURNING *",
        tuple(params)
    )
    return ok(rows[0])


# ============================================================
# DELETE /api/casas/<id> — desactivar casa (soft delete)
# ============================================================
@casa_bp.route("/casas/<int:casa_id>", methods=["DELETE"])
def desactivar_casa(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")
    pg_execute("UPDATE casa SET activa = FALSE WHERE id = %s", (casa_id,))
    return ok({"mensaje": f"Casa ID {casa_id} desactivada"})


# ============================================================
# GET /api/casas/<id>/ejercito — historial del ejército
# ============================================================
@casa_bp.route("/casas/<int:casa_id>/ejercito", methods=["GET"])
def historial_ejercito(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")
    rows = pg_query("""
        SELECT id, cantidad, fecha, nota
        FROM ejercito
        WHERE casa_id = %s
        ORDER BY fecha ASC
    """, (casa_id,))
    return ok({"casa_id": casa_id, "historial": rows})


# ============================================================
# POST /api/casas/<id>/ejercito — agregar snapshot ejército
# (dispara trg_militarizacion automáticamente en PostgreSQL)
# ============================================================
@casa_bp.route("/casas/<int:casa_id>/ejercito", methods=["POST"])
def agregar_ejercito(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")

    data = request.get_json() or {}
    cantidad = data.get("cantidad")
    nota     = data.get("nota", "")

    if not cantidad or int(cantidad) <= 0:
        return error("'cantidad' debe ser un entero positivo")

    rows = pg_query("""
        INSERT INTO ejercito (casa_id, cantidad, nota)
        VALUES (%s, %s, %s)
        RETURNING *
    """, (casa_id, int(cantidad), nota))

    # Verificar si el trigger subió la desconfianza
    casa = pg_query("SELECT nivel_desconfianza FROM casa WHERE id = %s", (casa_id,))

    return ok({
        "mensaje": "Snapshot de ejército registrado. El trigger trg_militarizacion fue evaluado.",
        "ejercito": rows[0],
        "nivel_desconfianza_actual": casa[0]["nivel_desconfianza"]
    }, 201)


# ============================================================
# GET /api/casas/<id>/produccion — historial de producción
# ============================================================
@casa_bp.route("/casas/<int:casa_id>/produccion", methods=["GET"])
def historial_produccion(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")
    rows = pg_query("""
        SELECT p.id, r.nombre AS recurso, r.es_prohibido,
               p.cantidad, p.fecha::text AS fecha
        FROM produccion p
        JOIN recurso r ON r.id = p.recurso_id
        WHERE p.casa_id = %s
        ORDER BY p.fecha ASC
    """, (casa_id,))
    return ok({"casa_id": casa_id, "produccion": rows})


# ============================================================
# POST /api/casas/<id>/produccion — registrar producción
# (si es Especia y supera 5000, trg_acumulacion_especia genera predicción)
# ============================================================
@casa_bp.route("/casas/<int:casa_id>/produccion", methods=["POST"])
def agregar_produccion(casa_id):
    if not _casa_o_404(casa_id):
        return not_found("Casa")

    data       = request.get_json() or {}
    recurso_id = data.get("recurso_id")
    cantidad   = data.get("cantidad")

    if not recurso_id or not cantidad:
        return error("Se requieren 'recurso_id' y 'cantidad'")
    if float(cantidad) <= 0:
        return error("'cantidad' debe ser positiva")

    # Verificar que el recurso existe
    recurso = pg_query("SELECT * FROM recurso WHERE id = %s", (int(recurso_id),))
    if not recurso:
        return error(f"Recurso ID {recurso_id} no existe")

    rows = pg_query("""
        INSERT INTO produccion (casa_id, recurso_id, cantidad)
        VALUES (%s, %s, %s)
        RETURNING *
    """, (casa_id, int(recurso_id), float(cantidad)))

    # Revisar si el trigger generó una predicción nueva
    pred = pg_query("""
        SELECT * FROM prediccion
        WHERE casa_id = %s AND tipo = 'Acumulación excesiva' AND cumplida = FALSE
        ORDER BY fecha DESC LIMIT 1
    """, (casa_id,))

    resp = {
        "mensaje": "Producción registrada. El trigger trg_acumulacion_especia fue evaluado.",
        "produccion": rows[0],
    }
    if pred:
        resp["alerta"] = "⚠️ UMBRAL SUPERADO: Se generó una predicción de Acumulación excesiva"
        resp["prediccion_generada"] = pred[0]

    return ok(resp, 201)
