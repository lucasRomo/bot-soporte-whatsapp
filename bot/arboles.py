"""Los pasos del diagnóstico, escritos como datos.

Cada paso tiene una pregunta y opciones. Una opción lleva a otro paso ("va") o a un final:
"resuelto" cierra la charla y "ticket" abre un reclamo con su prioridad.
Para cambiar cómo atiende el bot se edita este archivo, sin tocar el motor.
WhatsApp permite hasta 3 botones de 20 caracteres; hay una prueba que lo controla.
"""

PASOS = {
    # ---------- Sin internet ----------
    "sin_internet": {
        "pregunta": "Vamos a revisarlo juntos. Mirá la cajita donde entra la fibra: ¿cómo está la luz que dice LOS o PON?",
        "opciones": {
            "roja": {"boton": "Está roja", "palabras": ["roja", "rojo", "titila"], "ticket": {
                "detalle": "Luz LOS en rojo: no llega señal por la fibra", "prioridad": "alta",
                "aviso": "La luz roja quiere decir que no te está llegando señal por la fibra. Eso no se arregla desde tu casa: va un técnico."}},
            "verde": {"boton": "Está verde", "palabras": ["verde", "fija", "bien"], "va": "reiniciar"},
            "apagada": {"boton": "Todo apagado", "palabras": ["apagada", "apagado", "nada", "ninguna"], "va": "enchufe"},
        },
    },
    "enchufe": {
        "pregunta": "Si está todo apagado, no le llega corriente. Probá la fuente en otro enchufe. ¿Prendió?",
        "opciones": {
            "si": {"boton": "Sí, prendió", "palabras": ["prendio"], "va": "volvio"},
            "no": {"boton": "Sigue apagado", "palabras": ["apagado", "sigue"], "ticket": {
                "detalle": "El equipo no enciende en ningún enchufe: posible fuente quemada", "prioridad": "alta",
                "aviso": "Entonces es la fuente o el equipo. Te lo cambiamos sin cargo."}},
        },
    },
    "reiniciar": {
        "pregunta": "La señal llega bien. Desenchufá el equipo, contá 30 segundos y enchufalo de nuevo. Tarda unos 2 minutos en arrancar. ¿Volvió?",
        "opciones": {
            "si": {"boton": "Sí, volvió", "palabras": ["volvio", "anda", "funciona"], "resuelto": True},
            "no": {"boton": "No, sigue igual", "palabras": ["igual", "sigue"], "va": "equipos"},
        },
    },
    "equipos": {
        "pregunta": "¿Te pasa en todos los equipos de la casa o en uno solo?",
        "opciones": {
            "todos": {"boton": "En todos", "palabras": ["todos", "todo", "ninguno"], "ticket": {
                "detalle": "Hay señal de fibra pero ningún equipo navega después de reiniciar", "prioridad": "alta",
                "aviso": "Con señal y sin navegar, lo tiene que mirar el equipo de redes."}},
            "uno": {"boton": "En uno solo", "palabras": ["uno", "solo", "celular", "compu", "tele"], "va": "olvidar_red"},
        },
    },
    "olvidar_red": {
        "pregunta": "Entonces internet anda y el problema es ese equipo. Entrá a sus redes wifi, tocá «Olvidar esta red» y volvé a conectarte con la clave. ¿Anduvo?",
        "opciones": {
            "si": {"boton": "Sí, anduvo", "palabras": ["anduvo", "anda", "conecto"], "resuelto": True},
            "no": {"boton": "No", "palabras": ["sigue", "igual"], "ticket": {
                "detalle": "Un solo equipo no se conecta aunque se olvidó la red", "prioridad": "baja",
                "aviso": "Te va a llamar alguien para verlo con vos."}},
        },
    },
    "volvio": {
        "pregunta": "Buenísimo. Esperá 2 minutos a que arranque. ¿Ya tenés internet?",
        "opciones": {
            "si": {"boton": "Sí", "palabras": ["tengo", "anda"], "resuelto": True},
            "no": {"boton": "No", "palabras": ["sigue"], "va": "sin_internet"},
        },
    },
    # ---------- Lento ----------
    "lento": {
        "pregunta": "¿Cómo está conectado el equipo que anda lento?",
        "opciones": {
            "cable": {"boton": "Por cable", "palabras": ["cable"], "va": "medir"},
            "wifi": {"boton": "Por wifi", "palabras": ["wifi", "inalambrico"], "va": "acercarse"},
        },
    },
    "acercarse": {
        "pregunta": "El wifi pierde fuerza con las paredes. Probá al lado del equipo, a menos de 2 metros. ¿Ahí anda bien?",
        "opciones": {
            "si": {"boton": "Sí, ahí va bien", "palabras": ["bien", "mejor"], "resuelto": True,
                   "cierre": "Entonces la conexión está bien y lo que falta es alcance. Poné el equipo en un lugar alto y al medio de la casa, lejos del microondas. Si no alcanza, un repetidor lo soluciona."},
            "no": {"boton": "No, igual de lento", "palabras": ["igual", "lento"], "va": "medir"},
        },
    },
    "medir": {
        "pregunta": "Entrá a fast.com y decime qué número te da. Tu plan es de {megas} megas.",
        "numero": "velocidad",
    },
    # ---------- Wifi ----------
    "wifi": {
        "pregunta": "¿Qué necesitás con el wifi?",
        "opciones": {
            "clave": {"boton": "Cambiar la clave", "palabras": ["clave", "contrasena", "cambiar"], "va": "clave"},
            "alcance": {"boton": "No llega bien", "palabras": ["llega", "senal", "lejos", "pieza"], "va": "acercarse"},
            "conectar": {"boton": "No me conecta", "palabras": ["conecta"], "va": "olvidar_red"},
        },
    },
    "clave": {
        "pregunta": "Conectado a tu wifi, abrí 192.168.1.1 en el navegador. El usuario y la clave están en la etiqueta de abajo del equipo. Entrá a «Red inalámbrica», cambiá la clave y guardá. ¿Pudiste?",
        "opciones": {
            "si": {"boton": "Sí, listo", "palabras": ["pude", "listo"], "resuelto": True,
                   "cierre": "Genial. Acordate de volver a conectar todos los equipos con la clave nueva."},
            "no": {"boton": "No pude", "palabras": ["pude"], "ticket": {
                "detalle": "Necesita ayuda para cambiar la clave del wifi", "prioridad": "baja",
                "aviso": "No hay drama, lo hacemos nosotros a distancia."}},
        },
    },
}

CATEGORIAS = {"sin_internet": "Sin servicio", "lento": "Lentitud", "wifi": "Wifi", "humano": "Atención"}
