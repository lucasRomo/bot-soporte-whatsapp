from datetime import datetime, timedelta

import pytest

from bot.arboles import PASOS
from bot.base import Base
from bot.motor import Bot
from bot.texto import clasificar

TEL = "5493541000001"


class Reloj:
    def __init__(self):
        self.hora = datetime(2026, 12, 28, 10, 0)

    def __call__(self):
        return self.hora


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def bot(reloj):
    base = Base(ahora=reloj)
    base.cargar_cliente(TEL, "Marta", "Centro", 100, deuda=18500)
    return Bot(base)


def charlar(bot, *entradas):
    for e in entradas:
        r = bot.recibir(TEL, e)
    return r


@pytest.mark.parametrize("texto, esperada", [
    ("no tengo internet", "sin_internet"),
    ("Holaa no anda el intenet desde ayer", "sin_internet"),
    ("hola no me anda el intenet", "sin_internet"),
    ("buenas, se me cortó la internet", "sin_internet"),
    ("me kede sin internet", "sin_internet"),
    ("anda re lento", "lento"),
    ("Se traba todo cuando miro series", "lento"),
    ("quiero cambiar la contraseña del wifi", "wifi"),
    ("¿Cuánto debo?", "factura"),
    ("cuándo viene el técnico", "estado"),
    ("quiero hablar con una persona", "humano"),
    ("HOLA", "menu"),
    ("no me anda nada", "sin_internet"),
    ("asdf qwer", None),
])
def test_entiende_como_escribe_la_gente(texto, esperada):
    assert clasificar(texto)[0] == esperada


def test_los_botones_respetan_los_limites_de_whatsapp():
    for paso in PASOS.values():
        botones = [o["boton"] for o in paso.get("opciones", {}).values()]
        assert len(botones) <= 3
        assert all(len(b) <= 20 for b in botones)


def test_todos_los_caminos_llevan_a_un_paso_que_existe():
    for nombre, paso in PASOS.items():
        for o in paso.get("opciones", {}).values():
            assert "va" not in o or o["va"] in PASOS, nombre
            assert sum(k in o for k in ("va", "ticket", "resuelto")) == 1


def test_luz_roja_abre_ticket_de_prioridad_alta(bot):
    r = charlar(bot, "no tengo internet", "está roja")
    [ticket] = bot.base.tickets()
    assert ticket["prioridad"] == "alta"
    assert ticket["recorrido"] == [{"paso": "sin_internet", "respuesta": "Está roja"}]
    assert str(ticket["numero"]) in r.mensajes[0].texto


def test_si_se_arregla_reiniciando_no_molesta_a_nadie(bot):
    charlar(bot, "sin internet", "verde", "sí, volvió")
    assert bot.base.tickets() == []


def test_el_numero_de_la_opcion_tambien_sirve(bot):
    assert "Desenchufá" in charlar(bot, "sin internet", "2").mensajes[0].texto


def test_con_un_corte_en_la_zona_no_hace_perder_el_tiempo(bot):
    bot.base.cortar("Centro")
    r = charlar(bot, "no anda internet")
    assert "corte en Centro" in r.mensajes[0].texto
    assert r.mensajes[0].botones == []
    bot.base.reponer("Centro")
    assert charlar(bot, "no anda internet").mensajes[0].botones


@pytest.mark.parametrize("medida, prioridad", [("95", None), ("50 megas", "media"), ("me da 8", "alta")])
def test_la_prioridad_depende_de_la_velocidad_medida(bot, medida, prioridad):
    charlar(bot, "anda lento", "por cable", medida)
    assert [x["prioridad"] for x in bot.base.tickets()] == ([prioridad] if prioridad else [])


def test_no_duplica_reclamos_por_lo_mismo(bot):
    charlar(bot, "sin internet", "roja", "sigo sin internet", "todo apagado", "sigue apagado")
    [ticket] = bot.base.tickets()
    assert "Volvió a escribir" in ticket["detalle"]


def test_a_la_segunda_que_no_entiende_lo_pasa_a_una_persona(bot):
    assert not bot.base.charla(TEL)["con_persona"]
    charlar(bot, "xxxx", "yyyy")
    assert bot.base.charla(TEL)["con_persona"]


def test_mientras_atiende_una_persona_el_bot_se_calla(bot):
    charlar(bot, "quiero hablar con alguien")
    assert charlar(bot, "no tengo internet").mensajes == []


def test_puede_cambiar_de_tema_en_el_medio(bot):
    assert "18.500" in charlar(bot, "sin internet", "cuánto debo").mensajes[0].texto


def test_al_cerrar_pregunta_y_si_no_anda_reabre(bot):
    charlar(bot, "sin internet", "roja")
    numero = bot.base.tickets()[0]["numero"]
    _, avisos = bot.mover(numero, "resuelto")
    assert avisos[0].botones
    charlar(bot, "No, sigue igual")
    assert bot.base.ticket(numero)["estado"] == "en curso"


def test_una_charla_vieja_empieza_de_cero(bot, reloj):
    charlar(bot, "sin internet")
    reloj.hora += timedelta(hours=2)
    assert "Hola Marta" in charlar(bot, "hola").mensajes[0].texto


def test_los_vencidos_se_marcan_y_van_primero(bot, reloj):
    charlar(bot, "wifi", "cambiar la clave", "no pude", "sin internet", "roja")
    reloj.hora += timedelta(hours=5)
    primero, segundo = bot.base.tickets()
    assert (primero["prioridad"], primero["vencido"]) == ("alta", True)
    assert not segundo["vencido"]


def test_un_numero_desconocido_no_abre_tickets(bot):
    assert "no figura" in bot.recibir("000", "no tengo internet").mensajes[0].texto
    assert bot.base.tickets() == []
