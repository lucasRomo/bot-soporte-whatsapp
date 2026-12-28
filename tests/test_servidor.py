import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from bot.base import Base
from bot.servidor import crear_app

TEL = "5493541000001"
MESA = {"Authorization": "Bearer clave-de-prueba"}


@pytest.fixture
def todo():
    base, enviados = Base(), []
    base.cargar_cliente(TEL, "Marta", "Centro", 100)

    async def enviar(datos):
        enviados.append(datos)

    app = crear_app(base, enviar, secreto="secreto-de-prueba", verificacion="verificar", clave_mesa="clave-de-prueba")
    return TestClient(app), enviados


def aviso(texto, id_mensaje="1"):
    return {"entry": [{"changes": [{"value": {"messages": [
        {"id": id_mensaje, "from": TEL, "type": "text", "text": {"body": texto}}]}}]}]}


def mandar(web, datos, secreto="secreto-de-prueba"):
    cuerpo = json.dumps(datos).encode()
    firma = "sha256=" + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return web.post("/webhook", content=cuerpo, headers={"X-Hub-Signature-256": firma})


def test_meta_puede_verificar_el_webhook(todo):
    web, _ = todo
    datos = {"hub.mode": "subscribe", "hub.verify_token": "verificar", "hub.challenge": "123"}
    assert web.get("/webhook", params=datos).text == "123"
    assert web.get("/webhook", params={**datos, "hub.verify_token": "otro"}).status_code == 403


def test_contesta_con_botones(todo):
    web, enviados = todo
    assert mandar(web, aviso("no tengo internet")).status_code == 200
    assert enviados[0]["to"] == TEL
    assert len(enviados[0]["interactive"]["action"]["buttons"]) == 3


def test_rechaza_mensajes_con_firma_falsa(todo):
    web, enviados = todo
    assert mandar(web, aviso("hola"), secreto="otro").status_code == 401
    assert enviados == []


def test_un_aviso_repetido_se_contesta_una_sola_vez(todo):
    web, enviados = todo
    mandar(web, aviso("hola"))
    mandar(web, aviso("hola"))
    assert len(enviados) == 1


def test_ignora_los_avisos_de_leido(todo):
    web, enviados = todo
    assert mandar(web, {"entry": [{"changes": [{"value": {"statuses": [{"status": "read"}]}}]}]}).status_code == 200
    assert enviados == []


def test_la_mesa_necesita_clave(todo):
    web, _ = todo
    assert web.get("/tickets").status_code == 401
    assert web.get("/tickets", headers=MESA).json() == []


def test_la_mesa_mueve_tickets_y_el_cliente_se_entera(todo):
    web, enviados = todo
    mandar(web, aviso("sin internet", "1"))
    mandar(web, aviso("roja", "2"))
    numero = web.get("/tickets", headers=MESA).json()[0]["numero"]
    assert web.patch(f"/tickets/{numero}", json={"estado": "en curso"}, headers=MESA).json()["estado"] == "en curso"
    assert "técnico" in enviados[-1]["text"]["body"]
    assert web.patch(f"/tickets/{numero}", json={"estado": "volando"}, headers=MESA).status_code == 422
    assert web.patch("/tickets/9", json={"estado": "resuelto"}, headers=MESA).status_code == 404
