"""Traducción entre el bot y la API de WhatsApp Business de Meta."""

import hashlib
import hmac

from .motor import Mensaje


def firma_valida(cuerpo: bytes, firma: str | None, secreto: str) -> bool:
    """Meta firma cada aviso: si la firma no coincide, el mensaje no viene de WhatsApp."""
    esperada = "sha256=" + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, firma or "")


def leer(aviso: dict) -> list[tuple[str, str, str]]:
    """Saca (id, teléfono, texto) de un aviso. Ignora los de «entregado» y «leído»."""
    hallados = []
    for entrada in aviso.get("entry", []):
        for cambio in entrada.get("changes", []):
            for m in cambio.get("value", {}).get("messages", []):
                if m["type"] == "text":
                    contenido = m["text"]["body"]
                elif m["type"] == "interactive" and "button_reply" in m["interactive"]:
                    contenido = m["interactive"]["button_reply"]["title"]
                else:
                    contenido = "[archivo]"
                hallados.append((m["id"], m["from"], contenido))
    return hallados


def armar(telefono: str, m: Mensaje) -> dict:
    base = {"messaging_product": "whatsapp", "to": telefono}
    if not m.botones:
        return {**base, "type": "text", "text": {"body": m.texto}}
    return {**base, "type": "interactive", "interactive": {
        "type": "button", "body": {"text": m.texto},
        "action": {"buttons": [
            {"type": "reply", "reply": {"id": str(i), "title": b}} for i, b in enumerate(m.botones, 1)]}}}
