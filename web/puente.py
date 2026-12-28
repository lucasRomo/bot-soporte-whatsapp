"""Une la página con el bot. Los tickets del arranque salen de charlas de verdad, no están escritos a mano."""

import json
from datetime import datetime, timedelta

from bot.arboles import PASOS
from bot.base import Base
from bot.motor import Bot

MARTA = "5493541000001"


class Reloj:
    atraso = timedelta()

    def __call__(self):
        return datetime.now() - self.atraso


reloj = Reloj()
bot = Bot(Base(ahora=reloj))
for cliente in [
    (MARTA, "Marta", "Centro", 100, 18500),
    ("5493541000002", "Rubén", "La Cuesta", 300, 0),
    ("5493541000003", "Ailén", "Costa Azul", 50, 0),
    ("5493541000004", "Don Pepe", "Villa del Lago", 100, 0),
]:
    bot.base.cargar_cliente(*cliente)

for horas, telefono, charla in [
    (5, "5493541000002", ["no hay internet", "verde", "no", "en todos"]),
    (3, "5493541000004", ["como cambio la clave del wifi", "cambiar la clave", "no pude"]),
    (1, "5493541000003", ["se traba todo", "por cable", "me da 21"]),
]:
    reloj.atraso = timedelta(hours=horas)
    for entrada in charla:
        bot.recibir(telefono, entrada)
reloj.atraso = timedelta()


def _lista(mensajes):
    return [{"texto": m.texto, "botones": m.botones} for m in mensajes]


def recibir(entrada):
    r = bot.recibir(MARTA, entrada)
    return json.dumps({"mensajes": _lista(r.mensajes), "traza": r.traza})


def tickets():
    filas = bot.base.tickets()
    for f in filas:
        f["recorrido"] = [{"pregunta": PASOS[p["paso"]]["pregunta"].format(**f), "respuesta": p["respuesta"]} for p in f["recorrido"]]
        f["es_marta"] = f["telefono"] == MARTA
        f["con_persona"] = bool(bot.base.charla(f["telefono"])["con_persona"])
    return json.dumps(filas)


def mover(numero, estado):
    ticket, avisos = bot.mover(numero, estado)
    return json.dumps(_lista(avisos) if ticket["telefono"] == MARTA else [])


def contestar(telefono, texto):
    bot.responder_como_mesa(telefono, texto)


def corte(hay):
    (bot.base.cortar if hay else bot.base.reponer)("Centro")
