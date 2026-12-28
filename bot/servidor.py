"""Servidor: recibe los avisos de WhatsApp y le da datos a la mesa de ayuda."""

import json
import os
import secrets

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from . import whatsapp
from .base import ESTADOS, Base
from .motor import Bot, Mensaje


class Cambio(BaseModel):
    estado: str


class Texto(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)


def crear_app(base: Base, enviar, *, secreto: str, verificacion: str, clave_mesa: str) -> FastAPI:
    app = FastAPI(title="Bot de soporte por WhatsApp")
    bot = Bot(base)

    def solo_mesa(authorization: str = Header(default="")):
        if not secrets.compare_digest(authorization.encode(), f"Bearer {clave_mesa}".encode()):
            raise HTTPException(401, "Falta la clave de la mesa de ayuda")

    async def mandar(telefono: str, mensajes: list[Mensaje]):
        for m in mensajes:
            await enviar(whatsapp.armar(telefono, m))

    @app.get("/webhook")
    def verificar(modo: str = Query(alias="hub.mode"), token: str = Query(alias="hub.verify_token"),
                  desafio: str = Query(alias="hub.challenge")):
        if modo == "subscribe" and secrets.compare_digest(token.encode(), verificacion.encode()):
            return Response(desafio, media_type="text/plain")
        raise HTTPException(403, "Token de verificación incorrecto")

    @app.post("/webhook")
    async def recibir(request: Request, x_hub_signature_256: str | None = Header(default=None)):
        cuerpo = await request.body()
        if not whatsapp.firma_valida(cuerpo, x_hub_signature_256, secreto):
            raise HTTPException(401, "Firma inválida")
        for id_mensaje, telefono, contenido in whatsapp.leer(json.loads(cuerpo)):
            if not base.es_repetido(id_mensaje):
                await mandar(telefono, bot.recibir(telefono, contenido).mensajes)
        return {"ok": True}

    @app.get("/tickets", dependencies=[Depends(solo_mesa)])
    def tickets():
        return base.tickets()

    @app.patch("/tickets/{numero}", dependencies=[Depends(solo_mesa)])
    async def mover(numero: int, cambio: Cambio):
        if not base.ticket(numero):
            raise HTTPException(404, "Ese ticket no existe")
        if cambio.estado not in ESTADOS:
            raise HTTPException(422, f"El estado tiene que ser uno de: {', '.join(ESTADOS)}")
        ticket, avisos = bot.mover(numero, cambio.estado)
        await mandar(ticket["telefono"], avisos)
        return ticket

    @app.post("/tickets/{numero}/mensajes", dependencies=[Depends(solo_mesa)])
    async def contestar(numero: int, mensaje: Texto):
        ticket = base.ticket(numero)
        if not ticket:
            raise HTTPException(404, "Ese ticket no existe")
        await mandar(ticket["telefono"], [bot.responder_como_mesa(ticket["telefono"], mensaje.texto)])
        return {"ok": True}

    return app


def desde_entorno() -> FastAPI:
    """uvicorn --factory bot.servidor:desde_entorno"""
    faltan = [v for v in ("WHATSAPP_TOKEN", "WHATSAPP_NUMERO_ID", "WHATSAPP_SECRETO", "WHATSAPP_VERIFICACION",
                          "CLAVE_MESA") if not os.environ.get(v)]
    if faltan:
        raise RuntimeError(f"Faltan variables de entorno: {', '.join(faltan)}")
    url = f"https://graph.facebook.com/v23.0/{os.environ['WHATSAPP_NUMERO_ID']}/messages"
    cabeceras = {"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}"}

    async def enviar(datos: dict):
        async with httpx.AsyncClient(timeout=10) as http:
            (await http.post(url, json=datos, headers=cabeceras)).raise_for_status()

    return crear_app(Base(os.environ.get("BASE", "soporte.db")), enviar, secreto=os.environ["WHATSAPP_SECRETO"],
                     verificacion=os.environ["WHATSAPP_VERIFICACION"], clave_mesa=os.environ["CLAVE_MESA"])
