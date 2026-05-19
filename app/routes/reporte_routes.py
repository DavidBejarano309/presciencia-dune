"""
reporte_routes.py — Reportes de inteligencia con enriquecimiento desde MongoDB.

PostgreSQL guarda los reportes base (estructura fija).
MongoDB guarda la versión enriquecida (fuentes, evidencias, etiquetas).
Este módulo combina ambas fuentes para devolver el reporte completo.
"""
from flask import Blueprint, request
from app.db import pg_query, pg_execute, get_mongo_db
from app.utils.response import ok, error, not_found
from bson import ObjectId

reporte_bp = Blueprint("reportes", __name__)


def _mongo_reporte(reporte_pg_id: int) -> dict | None:
    """Busca el documento extendido en MongoDB por el ID de PostgreSQL."""
    db  = get_mongo_db()
    doc = db.reportes_extendidos.find_one({"reporte_pg_id": reporte_pg_id})
    if not doc:
        return None
    doc["_id"] = str(doc["_id"])           # ObjectId → string para JSON
    if "fecha" in doc and hasattr(doc["fecha"], "isoformat"):
        doc["fecha"] = doc["fecha"].isoformat()
    return doc


# ============================================================
# GET /api/reportes — listar reportes (PG) con flag de si tienen doc Mongo
# ============================================================
@reporte_bp.route("/reportes", methods=["GET"])
def listar_reportes():
    rows = pg_query("""
        SELECT
            ri.id, ri.descripcion, ri.fecha::text AS fecha, ri.nivel_confianza,
            ri.clasificacion, ri.mongo_id,
            c.nombre  AS casa_objetivo,
            p.nombre  AS reportado_por
        FROM reporte_inteligencia ri
        JOIN casa      c ON c.id = ri.casa_objetivo_id
        JOIN personaje p ON p.id = ri.personaje_id
        ORDER BY ri.fecha DESC, ri.nivel_confianza DESC
    """)

    db = get_mongo_db()
    ids_en_mongo = set(
        doc["reporte_pg_id"]
        for doc in db.reportes_extendidos.find({}, {"reporte_pg_id": 1})
    )

    for r in rows:
        r["tiene_detalle_mongo"] = r["id"] in ids_en_mongo

    return ok(rows)


# ============================================================
# GET /api/reportes/<id> — reporte completo (PG + Mongo combinados)
# ============================================================
@reporte_bp.route("/reportes/<int:rep_id>", methods=["GET"])
def obtener_reporte(rep_id):
    pg = pg_query("""
        SELECT ri.*, c.nombre AS casa_objetivo, p.nombre AS reportado_por
        FROM reporte_inteligencia ri
        JOIN casa      c ON c.id = ri.casa_objetivo_id
        JOIN personaje p ON p.id = ri.personaje_id
        WHERE ri.id = %s
    """, (rep_id,))
    if not pg:
        return not_found("Reporte")

    mongo_doc = _mongo_reporte(rep_id)

    return ok({
        "fuente_postgresql": pg[0],
        "fuente_mongodb": mongo_doc,
        "combinado": {
            "descripcion":      pg[0]["descripcion"],
            "nivel_confianza":  pg[0]["nivel_confianza"],
            "clasificacion":    pg[0]["clasificacion"],
            "casa_objetivo":    pg[0]["casa_objetivo"],
            "reportado_por":    pg[0]["reportado_por"],
            # Campos enriquecidos de MongoDB (pueden ser None si no existe)
            "fuentes":   mongo_doc["fuentes"]   if mongo_doc else None,
            "evidencias": mongo_doc["evidencias"] if mongo_doc else None,
            "etiquetas": mongo_doc["etiquetas"] if mongo_doc else None,
        }
    })


# ============================================================
# GET /api/reportes/mongo/buscar — búsquedas sobre MongoDB
# Query params: etiqueta, casa_id, min_confianza
# ============================================================
@reporte_bp.route("/reportes/mongo/buscar", methods=["GET"])
def buscar_mongo():
    db     = get_mongo_db()
    filtro = {}

    etiqueta     = request.args.get("etiqueta")
    casa_id      = request.args.get("casa_id")
    min_confianza = request.args.get("min_confianza")

    if etiqueta:
        filtro["etiquetas"] = {"$in": [etiqueta]}
    if casa_id:
        filtro["casa_objetivo.id"] = int(casa_id)
    if min_confianza:
        filtro["nivel_confianza"] = {"$gte": int(min_confianza)}

    docs = list(db.reportes_extendidos.find(
        filtro,
        {"_id": 0, "reporte_pg_id": 1, "descripcion": 1,
         "nivel_confianza": 1, "etiquetas": 1, "casa_objetivo": 1}
    ).sort("nivel_confianza", -1))

    return ok({"total": len(docs), "resultados": docs})


# ============================================================
# GET /api/reportes/mongo/agregaciones — estadísticas MongoDB
# ============================================================
@reporte_bp.route("/reportes/mongo/agregaciones", methods=["GET"])
def agregaciones_mongo():
    db = get_mongo_db()

    # Agregación 1: stats de confianza por casa
    por_casa = list(db.reportes_extendidos.aggregate([
        {"$group": {
            "_id": "$casa_objetivo.nombre",
            "total_reportes":      {"$sum": 1},
            "promedio_confianza":  {"$avg": "$nivel_confianza"},
            "max_confianza":       {"$max": "$nivel_confianza"}
        }},
        {"$sort": {"promedio_confianza": -1}}
    ]))

    # Agregación 2: etiquetas más frecuentes
    etiquetas = list(db.reportes_extendidos.aggregate([
        {"$unwind": "$etiquetas"},
        {"$group": {"_id": "$etiquetas", "frecuencia": {"$sum": 1}}},
        {"$sort": {"frecuencia": -1}},
        {"$limit": 10}
    ]))

    # Agregación 3: por clasificación
    por_clasificacion = list(db.reportes_extendidos.aggregate([
        {"$group": {
            "_id": "$clasificacion",
            "total": {"$sum": 1},
            "promedio_confianza": {"$avg": "$nivel_confianza"}
        }},
        {"$sort": {"total": -1}}
    ]))

    return ok({
        "por_casa": por_casa,
        "etiquetas_mas_frecuentes": etiquetas,
        "por_clasificacion": por_clasificacion
    })


# ============================================================
# POST /api/reportes/mongo/log — registrar log de acción en MongoDB
# ============================================================
@reporte_bp.route("/reportes/mongo/log", methods=["POST"])
def registrar_log():
    data = request.get_json() or {}
    tipo_accion   = data.get("tipo_accion")
    ejecutado_por = data.get("ejecutado_por", "sistema")
    detalle       = data.get("detalle", {})

    tipos_validos = [
        "SP_ACCION_PERSONAJE", "SP_TRANSFERIR_PLANETA",
        "FN_CALCULAR_PRECISION", "TRIGGER_MILITARIZACION",
        "TRIGGER_ESPECIA", "CONSULTA"
    ]
    if tipo_accion not in tipos_validos:
        return error(f"tipo_accion inválido. Debe ser uno de: {tipos_validos}")

    from datetime import datetime
    db  = get_mongo_db()
    doc = {
        "tipo_accion":    tipo_accion,
        "fecha":          datetime.utcnow(),
        "ejecutado_por":  ejecutado_por,
        "detalle":        detalle,
        "exitoso":        True
    }
    resultado = db.logs_sistema.insert_one(doc)

    return ok({
        "mensaje": "Log registrado en MongoDB",
        "log_id": str(resultado.inserted_id)
    }, 201)
