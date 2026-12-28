"""El cerebro del bot. No sabe nada de WhatsApp: recibe texto y devuelve mensajes.

Por eso el mismo archivo atiende el webhook real, las pruebas y la demo del navegador.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import texto as t
from .arboles import CATEGORIAS, PASOS
from .base import HORAS, Base

OLVIDO = timedelta(minutes=30)  # si la charla se enfría, se empieza de nuevo


@dataclass
class Mensaje:
    texto: str
    botones: list[str] = field(default_factory=list)


@dataclass
class Respuesta:
    mensajes: list[Mensaje] = field(default_factory=list)
    traza: list[str] = field(default_factory=list)  # qué fue pensando, para el panel


class Bot:
    def __init__(self, base: Base, empresa: str = "Fibra del Cerro"):
        self.base = base
        self.empresa = empresa

    # ---------- Entrada ----------
    def recibir(self, telefono: str, entrada: str) -> Respuesta:
        r = Respuesta()
        self.base.anotar(telefono, "cliente", entrada)
        cliente = self.base.cliente(telefono)
        c = self.base.charla(telefono)

        if not cliente:
            r.traza.append("El número no figura como cliente")
            r.mensajes.append(Mensaje(
                f"Hola, soy el asistente de {self.empresa}. Este número no figura como cliente. "
                "Escribinos desde el teléfono del titular o llamá a la oficina."))
        elif c["con_persona"]:
            r.traza.append("Lo atiende una persona: el bot no interviene")
        else:
            if c["paso"] and self._se_enfrio(c):
                r.traza.append("Pasaron más de 30 minutos: arranca una charla nueva")
                self._soltar(c)
            self._atender(cliente, c, entrada, r)
            self.base.guardar_charla(c)

        for m in r.mensajes:
            self.base.anotar(telefono, "bot", m.texto)
        return r

    def _se_enfrio(self, c) -> bool:
        return self.base.ahora() - datetime.fromisoformat(c["actualizada"]) > OLVIDO

    def _soltar(self, c):
        c.update(tema=None, paso=None, recorrido=[], fallos=0)

    # ---------- Decidir ----------
    def _atender(self, cliente, c, entrada, r):
        if c["paso"] == "confirmar":
            return self._confirmar(cliente, c, entrada, r)
        if c["paso"] and self._avanzar(cliente, c, entrada, r):
            return
        intencion, puntos, halladas = t.clasificar(entrada)
        if intencion:
            r.traza.append(f"Entendió «{intencion.replace('_', ' ')}» por: {', '.join(halladas)}")
            self._soltar(c)
            return getattr(self, f"_{intencion}", self._diagnosticar)(cliente, c, intencion, r)
        self._no_entendi(cliente, c, r)

    def _no_entendi(self, cliente, c, r):
        c["fallos"] += 1
        r.traza.append(f"No entendió ({c['fallos']} de 2)")
        if c["fallos"] >= 2:
            r.traza.append("Dos intentos sin entender: lo pasa a una persona")
            return self._humano(cliente, c, "humano", r)
        if c["paso"]:
            r.mensajes.append(Mensaje("Perdón, no te entendí."))
            return self._preguntar(cliente, c, r)
        r.mensajes.append(Mensaje("No llegué a entenderte. ¿Es por alguno de estos temas?",
                                  ["No tengo internet", "Anda lento", "Hablar con alguien"]))

    # ---------- Diagnóstico ----------
    def _diagnosticar(self, cliente, c, intencion, r):
        c["tema"] = intencion
        if intencion == "sin_internet" and self.base.hay_corte(cliente["zona"]):
            r.traza.append(f"Hay un corte cargado en {cliente['zona']}: no hace falta diagnosticar")
            r.mensajes.append(Mensaje(
                f"{cliente['nombre']}, hay un corte en {cliente['zona']} y ya hay una cuadrilla trabajando. "
                "No es tu equipo, así que no toques nada. Te aviso por acá cuando vuelva."))
            return self._soltar(c)
        c["paso"] = intencion
        self._preguntar(cliente, c, r)

    def _preguntar(self, cliente, c, r):
        paso = PASOS[c["paso"]]
        botones = [o["boton"] for o in paso.get("opciones", {}).values()]
        r.mensajes.append(Mensaje(paso["pregunta"].format(**cliente), botones))

    def _elegir(self, paso, entrada):
        """Qué opción quiso decir: el botón exacto, el número, un sí/no o una palabra suelta."""
        opciones = paso["opciones"]
        limpio = t.normalizar(entrada)
        for clave, o in opciones.items():
            if limpio == t.normalizar(o["boton"]):
                return clave
        if limpio.isdigit() and 1 <= int(limpio) <= len(opciones):
            return list(opciones)[int(limpio) - 1]
        if "si" in opciones and t.es_si(entrada):
            return "si"
        if "no" in opciones and t.es_no(entrada):
            return "no"
        palabras = limpio.split()
        posibles = [k for k, o in opciones.items() if any(t.contiene(palabras, p) for p in o["palabras"])]
        return posibles[0] if len(posibles) == 1 else None

    def _avanzar(self, cliente, c, entrada, r) -> bool:
        paso = PASOS[c["paso"]]
        if "numero" in paso:
            return self._medicion(cliente, c, entrada, r)
        clave = self._elegir(paso, entrada)
        if clave is None:
            return False
        o = paso["opciones"][clave]
        c["fallos"] = 0
        c["recorrido"].append({"paso": c["paso"], "respuesta": o["boton"]})
        r.traza.append(f"Paso «{c['paso'].replace('_', ' ')}»: {o['boton'].lower()}")
        if "va" in o:
            c["paso"] = o["va"]
            self._preguntar(cliente, c, r)
        elif "ticket" in o:
            self._reclamo(cliente, c, r, **o["ticket"])
        else:
            r.traza.append("Resuelto sin abrir ticket")
            r.mensajes.append(Mensaje(o.get("cierre", "¡Qué bueno! Quedó solucionado. Cualquier cosa, escribime.")))
            self._soltar(c)
        return True

    def _medicion(self, cliente, c, entrada, r) -> bool:
        medido = t.primer_numero(entrada)
        if medido is None:
            return False
        plan = cliente["megas"]
        porcentaje = round(100 * medido / plan)
        c["fallos"] = 0
        c["recorrido"].append({"paso": "medir", "respuesta": f"{medido} de {plan} megas"})
        r.traza.append(f"Midió {medido} de {plan} megas: {porcentaje} %")
        if porcentaje >= 70:
            r.mensajes.append(Mensaje(
                f"Te llegan {medido} de {plan} megas: la conexión está bien. Si una página puntual anda lenta, "
                "suele ser esa página. Fijate también si hay algo descargando en otro equipo."))
            self._soltar(c)
        else:
            self._reclamo(cliente, c, r, detalle=f"Recibe {medido} de {plan} megas ({porcentaje} %)",
                          prioridad="media" if porcentaje >= 30 else "alta",
                          aviso=f"Te tendrían que llegar {plan} megas y te llegan {medido}. Eso no está bien.")
        return True

    def _reclamo(self, cliente, c, r, detalle, prioridad, aviso):
        ticket, nuevo = self.base.abrir_ticket(
            cliente["telefono"], CATEGORIAS[c["tema"]], detalle, prioridad, c["recorrido"])
        if nuevo:
            r.traza.append(f"Abre el ticket {ticket['numero']} con prioridad {prioridad}")
            cierre = f"Abrí el reclamo {ticket['numero']}. Te respondemos en menos de {HORAS[prioridad]} horas."
        else:
            r.traza.append(f"Ya tenía el ticket {ticket['numero']} abierto: suma el dato ahí")
            cierre = f"Ya tenías abierto el reclamo {ticket['numero']}, así que lo sumé ahí."
        r.mensajes.append(Mensaje(f"{aviso} {cierre}"))
        self._soltar(c)

    # ---------- Otros temas ----------
    def _menu(self, cliente, c, _, r):
        r.mensajes.append(Mensaje(
            f"Hola {cliente['nombre']}, soy el asistente de {self.empresa}. Contame qué te pasa con tus palabras o elegí:",
            ["No tengo internet", "Anda lento", "Ver mi factura"]))

    def _gracias(self, cliente, c, _, r):
        r.mensajes.append(Mensaje(f"De nada, {cliente['nombre']}. Que andes bien."))

    def _factura(self, cliente, c, _, r):
        if cliente["deuda"]:
            monto = f"{cliente['deuda']:,}".replace(",", ".")
            r.mensajes.append(Mensaje(
                f"Tenés un saldo de $ {monto}. Podés pagarlo por transferencia al alias fibra.del.cerro. "
                "Por acá nunca te vamos a pedir datos de tu tarjeta."))
        else:
            r.mensajes.append(Mensaje("Estás al día, no debés nada."))

    def _estado(self, cliente, c, _, r):
        abiertos = [x for x in self.base.tickets_de(cliente["telefono"]) if x["estado"] != "resuelto"]
        if not abiertos:
            r.mensajes.append(Mensaje("No tenés reclamos abiertos. ¿Necesitás algo?",
                                      ["No tengo internet", "Anda lento", "Hablar con alguien"]))
        for x in abiertos:
            estado = "todavía sin asignar" if x["estado"] == "nuevo" else "en manos de un técnico"
            vence = datetime.fromisoformat(x["vence"]).strftime("%d/%m a las %H:%M")
            r.mensajes.append(Mensaje(f"Reclamo {x['numero']}: {x['detalle']}. Está {estado}. Respuesta antes del {vence}."))

    def _humano(self, cliente, c, _, r):
        c["tema"] = "humano"
        ticket, _nuevo = self.base.abrir_ticket(
            cliente["telefono"], CATEGORIAS["humano"], "Pidió hablar con una persona", "media", c["recorrido"])
        r.traza.append(f"Deriva a la mesa con el ticket {ticket['numero']} y se corre")
        r.mensajes.append(Mensaje("Te paso con una persona del equipo. Seguí escribiendo por acá, que te lee ella."))
        self._soltar(c)
        c["con_persona"] = 1

    # ---------- Lo que hace la mesa de ayuda ----------
    def responder_como_mesa(self, telefono, texto) -> Mensaje:
        self.base.anotar(telefono, "mesa", texto)
        return Mensaje(texto)

    def mover(self, numero, estado) -> tuple[dict, list[Mensaje]]:
        """Cambia el estado de un ticket y le avisa al cliente."""
        antes = self.base.ticket(numero)
        ticket = self.base.mover_ticket(numero, estado)
        if antes["estado"] == estado:
            return ticket, []
        c = self.base.charla(ticket["telefono"])
        if estado == "en curso":
            aviso = Mensaje(f"Tu reclamo {numero} ya lo tiene un técnico.")
        elif estado == "resuelto":
            c.update(con_persona=0, tema=str(numero), paso="confirmar", recorrido=[], fallos=0)
            self.base.guardar_charla(c)
            aviso = Mensaje(f"Cerramos el reclamo {numero}. ¿Quedó todo funcionando?", ["Sí, gracias", "No, sigue igual"])
        else:
            return ticket, []
        self.base.anotar(ticket["telefono"], "bot", aviso.texto)
        return ticket, [aviso]

    def _confirmar(self, cliente, c, entrada, r):
        numero = int(c["tema"])
        if t.es_no(entrada):
            self.base.mover_ticket(numero, "en curso")
            r.traza.append(f"El cliente dice que no: reabre el ticket {numero}")
            r.mensajes.append(Mensaje(f"Reabrí el reclamo {numero} y le avisé al técnico. Perdón por la vuelta."))
            return self._soltar(c)
        if t.es_si(entrada):
            r.traza.append("El cliente confirma la solución")
            r.mensajes.append(Mensaje("¡Buenísimo! Gracias por avisar."))
            return self._soltar(c)
        self._soltar(c)
        self._atender(cliente, c, entrada, r)
