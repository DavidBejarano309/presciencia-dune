"""
imperio_routes.py — Vista panorámica del estado del Imperio.

Combina datos de PostgreSQL y MongoDB para generar el informe
de inteligencia global que es el corazón del Sistema de Presciencia.
"""
from flask import Blueprint
from app.db import pg_query, get_mongo_db
from app.utils.response import ok, error

imperio_bp = Blueprint("imperio", __name__)


# ============================================================
# GET /api/imperio/informe — dashboard completo del sistema
# ============================================================
@imperio_bp.route("/imperio/informe", methods=["GET"])
def informe_imperio():
    # ── Estado de las Casas ────────────────────────────────────
    casas = pg_query("""
        SELECT
            c.id, c.nombre, c.poder_politico, c.nivel_desconfianza, c.activa,
            (SELECT cantidad FROM ejercito
             WHERE casa_id = c.id ORDER BY fecha DESC LIMIT 1) AS tropas_actuales,
            (SELECT COALESCE(SUM(p.cantidad), 0)
             FROM produccion p WHERE p.casa_id = c.id AND p.recurso_id = 1) AS total_especia,
            -- predicciones activas de riesgo alto
            (SELECT COUNT(*) FROM prediccion
             WHERE casa_id = c.id AND cumplida = FALSE AND riesgo >= 7) AS alertas_activas
        FROM casa c WHERE c.activa = TRUE
        ORDER BY c.poder_politico DESC
    """)

    # ── Predicciones de mayor riesgo (pendientes) ──────────────
    alertas_criticas = pg_query("""
        SELECT pred.id, pred.tipo, pred.riesgo, pred.fecha::text AS fecha,
               c.nombre AS casa
        FROM prediccion pred
        JOIN casa c ON c.id = pred.casa_id
        WHERE pred.cumplida = FALSE AND pred.riesgo >= 7
        ORDER BY pred.riesgo DESC
        LIMIT 5
    """)

    # ── Última actividad en MongoDB ────────────────────────────
    db = get_mongo_db()
    logs_recientes = list(db.logs_sistema.find(
        {},
        {"_id": 0, "tipo_accion": 1, "fecha": 1, "ejecutado_por": 1}
    ).sort("fecha", -1).limit(5))

    for log in logs_recientes:
        if "fecha" in log and hasattr(log["fecha"], "isoformat"):
            log["fecha"] = log["fecha"].isoformat()

    # ── Estadísticas globales ──────────────────────────────────
    stats_pg = pg_query("""
        SELECT
            (SELECT COUNT(*) FROM casa       WHERE activa = TRUE) AS casas_activas,
            (SELECT COUNT(*) FROM personaje  WHERE estado = 'Vivo') AS personajes_vivos,
            (SELECT COUNT(*) FROM prediccion WHERE cumplida = FALSE) AS predicciones_pendientes,
            (SELECT COUNT(*) FROM prediccion WHERE cumplida = TRUE)  AS predicciones_cumplidas,
            (SELECT COUNT(*) FROM evento     WHERE verificado = TRUE) AS eventos_verificados,
            (SELECT ROUND(AVG(precision_evaluada),2) FROM prediccion
             WHERE precision_evaluada IS NOT NULL) AS precision_media_sistema
    """)[0]

    stats_mongo = {
        "reportes_extendidos": db.reportes_extendidos.count_documents({}),
        "logs_sistema":        db.logs_sistema.count_documents({}),
        "sesiones":            db.sesiones_presciencia.count_documents({})
    }

    return ok({
        "titulo": "Sistema de Presciencia — Estado del Imperio Conocido",
        "estadisticas_postgresql": stats_pg,
        "estadisticas_mongodb":    stats_mongo,
        "casas_activas":           casas,
        "alertas_criticas":        alertas_criticas,
        "actividad_reciente_mongo": logs_recientes
    })


# ============================================================
# GET /api/imperio/ranking/riesgo
# ============================================================
@imperio_bp.route("/imperio/ranking/riesgo", methods=["GET"])
def ranking_riesgo():
    rows = pg_query("""
        SELECT
            c.nombre,
            c.nivel_desconfianza,
            c.poder_politico,
            COUNT(pred.id) FILTER (WHERE pred.cumplida = FALSE) AS predicciones_activas,
            MAX(pred.riesgo) FILTER (WHERE pred.cumplida = FALSE) AS riesgo_max_activo
        FROM casa c
        LEFT JOIN prediccion pred ON pred.casa_id = c.id
        WHERE c.activa = TRUE
        GROUP BY c.id, c.nombre, c.nivel_desconfianza, c.poder_politico
        ORDER BY c.nivel_desconfianza DESC, riesgo_max_activo DESC NULLS LAST
    """)
    return ok(rows)


# ============================================================
# GET /api/imperio/comparar/<id_a>/<id_b>
# ============================================================
@imperio_bp.route("/imperio/comparar/<int:id_a>/<int:id_b>", methods=["GET"])
def comparar_casas(id_a, id_b):
    if id_a == id_b:
        return error("Debes comparar dos casas distintas")

    def _datos_casa(cid):
        rows = pg_query("""
            SELECT
                c.nombre, c.poder_politico, c.nivel_desconfianza,
                (SELECT cantidad FROM ejercito
                 WHERE casa_id = c.id ORDER BY fecha DESC LIMIT 1) AS tropas,
                (SELECT COALESCE(SUM(p.cantidad), 0)
                 FROM produccion p WHERE p.casa_id = c.id AND p.recurso_id = 1) AS especia,
                (SELECT COUNT(*) FROM prediccion
                 WHERE casa_id = c.id AND cumplida = FALSE) AS predicciones_pendientes,
                (SELECT COUNT(*) FROM personaje
                 WHERE casa_id = c.id AND estado = 'Vivo') AS personajes_vivos
            FROM casa c WHERE c.id = %s
        """, (cid,))
        return rows[0] if rows else None

    a = _datos_casa(id_a)
    b = _datos_casa(id_b)

    if not a: return error(f"Casa ID {id_a} no encontrada", 404)
    if not b: return error(f"Casa ID {id_b} no encontrada", 404)

    return ok({
        "casa_a": a,
        "casa_b": b,
        "ventaja_militar": a["nombre"] if (a["tropas"] or 0) > (b["tropas"] or 0) else b["nombre"],
        "ventaja_especia": a["nombre"] if (a["especia"] or 0) > (b["especia"] or 0) else b["nombre"],
        "mayor_influencia": a["nombre"] if a["poder_politico"] > b["poder_politico"] else b["nombre"],
        "mas_sospechosa": a["nombre"] if a["nivel_desconfianza"] > b["nivel_desconfianza"] else b["nombre"]
    })


# ============================================================
# GET /api/imperio/eventos — todos los eventos verificados
# ============================================================
@imperio_bp.route("/imperio/eventos", methods=["GET"])
def listar_eventos():
    rows = pg_query("""
        SELECT
            e.id, e.tipo, e.descripcion, e.fecha::text AS fecha, e.verificado,
            co.nombre AS casa_origen,
            cd.nombre AS casa_objetivo
        FROM evento e
        JOIN casa co ON co.id = e.casa_origen_id
        LEFT JOIN casa cd ON cd.id = e.casa_objetivo_id
        ORDER BY e.fecha DESC
    """)
    return ok(rows)
