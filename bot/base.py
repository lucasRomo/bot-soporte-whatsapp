"""Todo lo que se guarda: clientes, charlas, tickets y cortes. SQL directo sobre SQLite."""

import json
import sqlite3
from datetime import datetime, timedelta

HORAS = {"alta": 4, "media": 24, "baja": 72}  # plazo de respuesta según prioridad
ESTADOS = ("nuevo", "en curso", "resuelto")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    telefono TEXT PRIMARY KEY,
    nombre   TEXT NOT NULL,
    zona     TEXT NOT NULL,
    megas    INTEGER NOT NULL,
    deuda    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS charlas (
    telefono    TEXT PRIMARY KEY,
    tema        TEXT,
    paso        TEXT,
    recorrido   TEXT NOT NULL DEFAULT '[]',
    fallos      INTEGER NOT NULL DEFAULT 0,
    con_persona INTEGER NOT NULL DEFAULT 0,
    actualizada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mensajes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    telefono TEXT NOT NULL,
    autor    TEXT NOT NULL CHECK (autor IN ('cliente', 'bot', 'mesa')),
    texto    TEXT NOT NULL,
    fecha    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    numero    INTEGER PRIMARY KEY AUTOINCREMENT,
    telefono  TEXT NOT NULL REFERENCES clientes(telefono),
    categoria TEXT NOT NULL,
    detalle   TEXT NOT NULL,
    prioridad TEXT NOT NULL CHECK (prioridad IN ('alta', 'media', 'baja')),
    estado    TEXT NOT NULL DEFAULT 'nuevo' CHECK (estado IN ('nuevo', 'en curso', 'resuelto')),
    recorrido TEXT NOT NULL DEFAULT '[]',
    creado    TEXT NOT NULL,
    vence     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cortes (zona TEXT PRIMARY KEY, desde TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recibidos (id TEXT PRIMARY KEY);
CREATE INDEX IF NOT EXISTS tickets_abiertos ON tickets (estado, vence);
INSERT OR IGNORE INTO sqlite_sequence (name, seq) SELECT 'tickets', 1000
    WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'tickets');
"""


class Base:
    def __init__(self, ruta: str = ":memory:", ahora=datetime.now):
        self.ahora = ahora
        self.db = sqlite3.connect(ruta, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(ESQUEMA)
        self.db.commit()

    def _fecha(self) -> str:
        return self.ahora().isoformat(timespec="seconds")

    # ---------- Clientes y cortes ----------
    def cargar_cliente(self, telefono, nombre, zona, megas, deuda=0):
        self.db.execute(
            "INSERT OR REPLACE INTO clientes VALUES (?, ?, ?, ?, ?)", (telefono, nombre, zona, megas, deuda)
        )
        self.db.commit()

    def cliente(self, telefono) -> dict | None:
        fila = self.db.execute("SELECT * FROM clientes WHERE telefono = ?", (telefono,)).fetchone()
        return dict(fila) if fila else None

    def cortar(self, zona):
        self.db.execute("INSERT OR IGNORE INTO cortes VALUES (?, ?)", (zona, self._fecha()))
        self.db.commit()

    def reponer(self, zona):
        self.db.execute("DELETE FROM cortes WHERE zona = ?", (zona,))
        self.db.commit()

    def hay_corte(self, zona) -> bool:
        return self.db.execute("SELECT 1 FROM cortes WHERE zona = ?", (zona,)).fetchone() is not None

    # ---------- Charlas ----------
    def charla(self, telefono) -> dict:
        fila = self.db.execute("SELECT * FROM charlas WHERE telefono = ?", (telefono,)).fetchone()
        if not fila:
            return {"telefono": telefono, "tema": None, "paso": None, "recorrido": [],
                    "fallos": 0, "con_persona": 0, "actualizada": None}
        return {**dict(fila), "recorrido": json.loads(fila["recorrido"])}

    def guardar_charla(self, c: dict):
        self.db.execute(
            "INSERT OR REPLACE INTO charlas VALUES (?, ?, ?, ?, ?, ?, ?)",
            (c["telefono"], c["tema"], c["paso"], json.dumps(c["recorrido"], ensure_ascii=False),
             c["fallos"], int(c["con_persona"]), self._fecha()),
        )
        self.db.commit()

    def anotar(self, telefono, autor, texto):
        self.db.execute(
            "INSERT INTO mensajes (telefono, autor, texto, fecha) VALUES (?, ?, ?, ?)",
            (telefono, autor, texto, self._fecha()),
        )
        self.db.commit()

    def mensajes(self, telefono) -> list[dict]:
        return [dict(f) for f in self.db.execute(
            "SELECT autor, texto, fecha FROM mensajes WHERE telefono = ? ORDER BY id", (telefono,))]

    def es_repetido(self, id_mensaje) -> bool:
        """WhatsApp reenvía un aviso si tardamos en contestar: el mismo mensaje se atiende una sola vez."""
        nuevo = self.db.execute("INSERT OR IGNORE INTO recibidos VALUES (?)", (id_mensaje,)).rowcount == 1
        self.db.commit()
        return not nuevo

    # ---------- Tickets ----------
    def abrir_ticket(self, telefono, categoria, detalle, prioridad, recorrido) -> tuple[dict, bool]:
        """Abre un reclamo. Si ya hay uno abierto por lo mismo, le suma el dato en vez de duplicarlo."""
        previo = self.db.execute(
            "SELECT numero, detalle FROM tickets WHERE telefono = ? AND categoria = ? AND estado != 'resuelto'",
            (telefono, categoria),
        ).fetchone()
        if previo:
            if detalle not in previo["detalle"]:
                self.db.execute("UPDATE tickets SET detalle = detalle || ? WHERE numero = ?",
                                (f". Volvió a escribir: {detalle}", previo["numero"]))
                self.db.commit()
            return self.ticket(previo["numero"]), False
        ahora = self.ahora()
        cursor = self.db.execute(
            "INSERT INTO tickets (telefono, categoria, detalle, prioridad, recorrido, creado, vence)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (telefono, categoria, detalle, prioridad, json.dumps(recorrido, ensure_ascii=False),
             ahora.isoformat(timespec="seconds"),
             (ahora + timedelta(hours=HORAS[prioridad])).isoformat(timespec="seconds")),
        )
        self.db.commit()
        return self.ticket(cursor.lastrowid), True

    def ticket(self, numero) -> dict | None:
        filas = self._tickets("WHERE t.numero = ?", (numero,))
        return filas[0] if filas else None

    def tickets(self) -> list[dict]:
        """Primero los abiertos, y entre esos el que vence antes."""
        return self._tickets("ORDER BY t.estado = 'resuelto', t.vence, t.numero")

    def tickets_de(self, telefono) -> list[dict]:
        return self._tickets("WHERE t.telefono = ? ORDER BY t.numero DESC", (telefono,))

    def _tickets(self, resto, datos=()) -> list[dict]:
        ahora = self._fecha()
        filas = self.db.execute(
            "SELECT t.*, c.nombre, c.zona, c.megas FROM tickets t JOIN clientes c USING (telefono) " + resto, datos)
        return [{**dict(f), "recorrido": json.loads(f["recorrido"]),
                 "vencido": f["estado"] != "resuelto" and f["vence"] < ahora} for f in filas]

    def mover_ticket(self, numero, estado) -> dict:
        if estado not in ESTADOS:
            raise ValueError(f"Estado desconocido: {estado}")
        self.db.execute("UPDATE tickets SET estado = ? WHERE numero = ?", (estado, numero))
        self.db.commit()
        return self.ticket(numero)
