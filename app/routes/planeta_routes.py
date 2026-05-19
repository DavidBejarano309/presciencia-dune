"""
planeta_routes.py — Planetas y transferencia de control entre Casas.

El endpoint /transferir llama al SP sp_transferir_control_planeta que:
  - Cierra el control actual (fecha_fin)
  - Abre control para la nueva Casa
  - Ajusta poder_politico de ambas casas (-10 / +10)
  - Todo en una transacción ACID (o todo ocurre o nada)
"""
from flask import Blueprint, request
from app.db import pg_query, pg_execute
from app.utils.response import ok, error, not_found
import psycopg2

planeta_bp = Blueprint("planetas", __name__)


# ============================================================
# GET /api/planetas
# ============================================================
@planeta_bp.route("/planetas", methods=["GET"])
def listar_planetas():
    rows = pg_query("""
        SELECT
            pl.id, pl.nombre, pl.tipo, pl.clima, pl.poblacion,
            -- Casa que lo controla actualmente (fecha_fin IS NULL)
            c.nombre AS controlado_por
        FROM planeta pl
        LEFT JOIN control_planeta cp ON cp.planeta_id = pl.id AND cp.fecha_fin IS NULL
        LEFT JOIN casa            c  ON c.id = cp.casa_id
        ORDER BY pl.nombre
    """)
    return ok(rows)


# ============================================================
# GET /api/planetas/<id>
# ============================================================
@planeta_bp.route("/planetas/<int:pl_id>", methods=["GET"])
def obtener_planeta(pl_id):
    rows = pg_query("SELECT * FROM planeta WHERE id = %s", (pl_id,))
    if not rows:
        return not_found("Planeta")

    historial = pg_query("""
        SELECT c.nombre AS casa, cp.fecha_inicio, cp.fecha_fin
        FROM control_planeta cp
        JOIN casa c ON c.id = cp.casa_id
        WHERE cp.planeta_id = %s
        ORDER BY cp.fecha_inicio
    """, (pl_id,))

    return ok({**rows[0], "historial_control": historial})


# ============================================================
# POST /api/planetas/transferir
# Llama a sp_transferir_control_planeta(planeta_id, origen_id, destino_id)
#
# Body JSON:
#   { "planeta_id": 1, "casa_origen_id": 1, "casa_destino_id": 2 }
# ============================================================
@planeta_bp.route("/planetas/transferir", methods=["POST"])
def transferir_control():
    data           = request.get_json() or {}
    planeta_id     = data.get("planeta_id")
    casa_origen_id = data.get("casa_origen_id")
    casa_destino_id = data.get("casa_destino_id")

    if not all([planeta_id, casa_origen_id, casa_destino_id]):
        return error("Se requieren 'planeta_id', 'casa_origen_id' y 'casa_destino_id'")

    if casa_origen_id == casa_destino_id:
        return error("La casa origen y destino deben ser diferentes")

    # Snapshots ANTES para mostrar el efecto ACID
    origen  = pg_query("SELECT nombre, poder_politico FROM casa WHERE id = %s", (casa_origen_id,))
    destino = pg_query("SELECT nombre, poder_politico FROM casa WHERE id = %s", (casa_destino_id,))
    if not origen:  return error(f"Casa origen ID {casa_origen_id} no existe")
    if not destino: return error(f"Casa destino ID {casa_destino_id} no existe")

    try:
        # ── LLAMADA AL STORED PROCEDURE ────────────────────────
        pg_execute(
            "CALL sp_transferir_control_planeta(%s, %s, %s)",
            (int(planeta_id), int(casa_origen_id), int(casa_destino_id))
        )
    except psycopg2.Error as e:
        # El SP lanza RAISE EXCEPTION con texto descriptivo
        msg = e.pgerror or str(e)
        return error(f"Error en sp_transferir_control_planeta: {msg}", 422)

    # Snapshots DESPUÉS
    origen_post  = pg_query("SELECT nombre, poder_politico FROM casa WHERE id = %s", (casa_origen_id,))[0]
    destino_post = pg_query("SELECT nombre, poder_politico FROM casa WHERE id = %s", (casa_destino_id,))[0]
    planeta      = pg_query("SELECT nombre FROM planeta WHERE id = %s", (planeta_id,))[0]

    return ok({
        "mensaje": f"Control del planeta '{planeta['nombre']}' transferido exitosamente.",
        "transaccion_acid": {
            "operaciones_ejecutadas": [
                "UPDATE control_planeta SET fecha_fin (cerrar control anterior)",
                "INSERT INTO control_planeta (abrir nuevo control)",
                f"UPDATE casa SET poder_politico -10 para {origen_post['nombre']}",
                f"UPDATE casa SET poder_politico +10 para {destino_post['nombre']}"
            ]
        },
        "efectos": {
            "casa_origen": {
                "nombre":              origen[0]["nombre"],
                "poder_politico_antes": origen[0]["poder_politico"],
                "poder_politico_ahora": origen_post["poder_politico"]
            },
            "casa_destino": {
                "nombre":              destino[0]["nombre"],
                "poder_politico_antes": destino[0]["poder_politico"],
                "poder_politico_ahora": destino_post["poder_politico"]
            }
        }
    })
