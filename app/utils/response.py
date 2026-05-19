from flask import jsonify


def ok(data, status=200):
    return jsonify({"data": data, "ok": True}), status


def error(mensaje, status=400):
    return jsonify({"error": mensaje, "ok": False}), status


def not_found(entidad):
    return jsonify({"error": f"{entidad} no encontrado/a", "ok": False}), 404





