"""
prediccion_routes.py — Consulta y evaluación de predicciones.

La evaluación llama a fn_calcular_precision(prediccion_id, evento_id),
función PostgreSQL que:
  - Calcula precisión: base 80% + bonus confianza + penalización por tiempo
  - Actualiza prediccion.precision_evaluada y prediccion.cumplida
  - Retorna el valor calculado
"""
from flask import Blueprint, request
from app.db import pg_query, pg_call_function
from app.utils.response import ok, error, not_found
import psycopg2

prediccion_bp = Blueprint("predicciones", __name__)


# ============================================================
# GET /api/predicciones — listar con info de casa y reporte
# ============================================================
@prediccion_bp.route("/predicciones", methods=["GET"])
def listar_predicciones():
    # Filtros opcionales por query params
    cumplida  = request.args.get("cumplida")   # "true" / "false"
    casa_id   = request.args.get("casa_id")
    min_riesgo = request.args.get("min_riesgo")

    sql = """
        SELECT
            pred.id,
            pred.tipo,
            pred.riesgo,
            pred.fecha::text AS fecha,
            pred.cumplida,
            pred.precision_evaluada,
            c.nombre  AS casa,
            ri.descripcion AS reporte_origen,
            ri.nivel_confianza,
            e.descripcion  AS evento_confirmador
        FROM prediccion pred
        JOIN casa                c  ON c.id  = pred.casa_id
        JOIN reporte_inteligencia ri ON ri.id = pred.reporte_id
        LEFT JOIN evento          e  ON e.id  = pred.evento_id
        WHERE 1=1
    """
    params = []
    if cumplida is not None:
        sql += " AND pred.cumplida = %s"
        params.append(cumplida.lower() == "true")
    if casa_id:
        sql += " AND pred.casa_id = %s"
        params.append(int(casa_id))
    if min_riesgo:
        sql += " AND pred.riesgo >= %s"
        params.append(int(min_riesgo))

    sql += " ORDER BY pred.riesgo DESC, pred.fecha DESC"
    rows = pg_query(sql, tuple(params) if params else None)
    return ok(rows)


# ============================================================
# GET /api/predicciones/<id>
# ============================================================
@prediccion_bp.route("/predicciones/<int:pred_id>", methods=["GET"])
def obtener_prediccion(pred_id):
    rows = pg_query("""
        SELECT pred.*, c.nombre AS casa,
               ri.descripcion AS reporte_origen, ri.nivel_confianza,
               e.descripcion  AS evento_confirmador
        FROM prediccion pred
        JOIN casa                c  ON c.id  = pred.casa_id
        JOIN reporte_inteligencia ri ON ri.id = pred.reporte_id
        LEFT JOIN evento          e  ON e.id  = pred.evento_id
        WHERE pred.id = %s
    """, (pred_id,))
    if not rows:
        return not_found("Predicción")
    return ok(rows[0])


# ============================================================
# POST /api/predicciones/<id>/evaluar
# Llama a fn_calcular_precision(prediccion_id, evento_id)
# ============================================================
@prediccion_bp.route("/predicciones/<int:pred_id>/evaluar", methods=["POST"])
def evaluar_prediccion(pred_id):
    rows = pg_query("SELECT * FROM prediccion WHERE id = %s", (pred_id,))
    if not rows:
        return not_found("Predicción")

    data      = request.get_json() or {}
    evento_id = data.get("evento_id")

    if not evento_id:
        return error("Se requiere 'evento_id' para evaluar la predicción")

    if not pg_query("SELECT 1 FROM evento WHERE id = %s", (int(evento_id),)):
        return error(f"Evento ID {evento_id} no existe")

    try:
        # ── LLAMADA A LA FUNCIÓN POSTGRESQL ────────────────────
        precision = pg_call_function(
            "SELECT fn_calcular_precision(%s, %s)",
            (pred_id, int(evento_id))
        )
    except psycopg2.Error as e:
        return error(f"Error en fn_calcular_precision: {e.pgerror or str(e)}", 422)

    # Devolver el estado actualizado
    pred = pg_query("""
        SELECT pred.*, e.descripcion AS evento_confirmador
        FROM prediccion pred LEFT JOIN evento e ON e.id = pred.evento_id
        WHERE pred.id = %s
    """, (pred_id,))[0]

    return ok({
        "mensaje": "Predicción evaluada con fn_calcular_precision()",
        "precision_calculada": float(precision),
        "prediccion": pred
    })


# ============================================================
# GET /api/predicciones/resumen — estadísticas del sistema
# ============================================================
@prediccion_bp.route("/predicciones/resumen", methods=["GET"])
def resumen_predicciones():
    stats = pg_query("""
        SELECT
            COUNT(*)                                          AS total,
            COUNT(*) FILTER (WHERE cumplida = TRUE)          AS cumplidas,
            COUNT(*) FILTER (WHERE cumplida = FALSE)         AS pendientes,
            ROUND(AVG(riesgo), 2)                            AS riesgo_promedio,
            ROUND(AVG(precision_evaluada) FILTER
                  (WHERE precision_evaluada IS NOT NULL), 2) AS precision_promedio,
            MAX(riesgo)                                      AS riesgo_maximo
        FROM prediccion
    """)[0]

    por_tipo = pg_query("""
        SELECT tipo, COUNT(*) AS cantidad, ROUND(AVG(riesgo),2) AS riesgo_promedio
        FROM prediccion
        GROUP BY tipo
        ORDER BY riesgo_promedio DESC
    """)

    return ok({
        "estadisticas_generales": stats,
        "por_tipo": por_tipo
    })
