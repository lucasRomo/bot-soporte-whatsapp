"""Entender lo que escribe la gente: con errores, sin tildes y a las apuradas."""

import re
import unicodedata
from difflib import SequenceMatcher

# Cada intención tiene palabras con un peso: 3 la define sola, 1 apenas la sugiere.
INTENCIONES = {
    "sin_internet": {
        "no tengo internet": 4, "sin internet": 4, "no anda internet": 4, "no hay internet": 4,
        "se corto internet": 4, "no funciona internet": 4, "me quede sin": 3, "no anda": 2,
        "no conecta": 2, "corte": 2, "cortado": 2, "luz roja": 3, "internet": 1, "modem": 1,
    },
    "lento": {
        "lento": 3, "lenta": 3, "se traba": 3, "tarda": 2, "se corta": 2, "lag": 3,
        "velocidad": 2, "megas": 2, "buffering": 3, "internet": 1,
    },
    "wifi": {
        "clave del wifi": 5, "contrasena del wifi": 5, "cambiar la clave": 5, "clave": 3,
        "contrasena": 3, "no llega el wifi": 4, "wifi": 2, "senal": 1,
    },
    "factura": {
        "factura": 3, "boleta": 3, "pagar": 3, "pago": 2, "vencimiento": 3, "cuanto debo": 4, "deuda": 3,
    },
    "estado": {
        "estado del reclamo": 5, "mi reclamo": 4, "numero de reclamo": 4, "reclamo": 3, "ticket": 3,
        "cuando vienen": 4, "cuando viene el tecnico": 5, "tecnico": 1,
    },
    "humano": {
        "hablar con alguien": 5, "hablar con una persona": 5, "persona": 3, "humano": 4,
        "operador": 4, "asesor": 3, "representante": 4,
    },
    "gracias": {"gracias": 3, "chau": 3, "nada mas": 3, "listo": 1},
    "menu": {"menu": 5, "volver": 4, "inicio": 3, "hola": 2, "buenas": 2, "buen dia": 2, "ayuda": 2},
}

# Palabras que se meten en el medio y no cambian el sentido: "no ME anda EL internet"
RELLENO = {"me", "nos", "te", "el", "la", "lo", "los", "las", "un", "una", "mi", "de", "del", "re", "muy", "ya"}

MINIMO = 2  # por debajo de esto el bot prefiere preguntar antes que adivinar


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni signos: "¡No anda el Wi-Fi!" queda "no anda el wifi"."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"
    )
    sin_tildes = sin_tildes.replace("wi-fi", "wifi").replace("wi fi", "wifi")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", sin_tildes)).strip()


def parecidas(a: str, b: str) -> bool:
    """Tolera errores de tipeo, pero solo en palabras largas: "tv" y "ty" no son lo mismo."""
    if a == b:
        return True
    if min(len(a), len(b)) < 5:
        return False
    return SequenceMatcher(None, a, b).ratio() >= 0.82


def contiene(palabras: list[str], frase: str) -> bool:
    """La frase aparece en el mensaje, palabra por palabra y en orden."""
    buscadas = frase.split()
    largo = len(buscadas)
    return any(
        all(parecidas(x, y) for x, y in zip(palabras[i : i + largo], buscadas))
        for i in range(len(palabras) - largo + 1)
    )


def sin_relleno(texto: str) -> list[str]:
    return [p for p in normalizar(texto).split() if p not in RELLENO]


def clasificar(texto: str) -> tuple[str | None, int, list[str]]:
    """Devuelve la intención, su puntaje y las palabras que la delataron."""
    palabras = sin_relleno(texto)
    mejor: tuple[str | None, int, list[str]] = (None, 0, [])
    for intencion, frases in INTENCIONES.items():
        halladas = [f for f in frases if contiene(palabras, " ".join(sin_relleno(f)))]
        puntos = sum(frases[f] for f in halladas)
        if puntos > mejor[1]:
            mejor = (intencion, puntos, halladas)
    return mejor if mejor[1] >= MINIMO else (None, mejor[1], mejor[2])


def es_si(texto: str) -> bool:
    return normalizar(texto).split(" ")[0] in {"si", "sip", "sisi", "dale", "ok", "claro", "obvio"}


def es_no(texto: str) -> bool:
    return normalizar(texto).split(" ")[0] in {"no", "nop", "nono", "todavia", "tampoco", "sigue"}


def primer_numero(texto: str) -> int | None:
    hallado = re.search(r"\d+", texto)
    return int(hallado.group()) if hallado else None
