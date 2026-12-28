# Bot de soporte por WhatsApp

Atiende por WhatsApp a los clientes de una empresa de internet: entiende el problema aunque esté escrito a las apuradas, hace el diagnóstico paso a paso y, si no se arregla, abre el ticket con todo lo que ya se probó.

**[Probar la demo](https://lucasromo.github.io/bot-soporte-whatsapp/)**: a la izquierda sos el cliente, a la derecha ves la mesa de ayuda. No hay servidor, el mismo código Python del bot corre en tu navegador.

## Qué hace

- **Entiende mensajes reales.** "hola no me anda el intenet" alcanza. Tolera errores de tipeo, faltas de tilde y palabras de más.
- **Diagnostica antes de abrir un reclamo.** Luces del equipo, reinicio, velocidad medida, un equipo o todos. Si se resuelve ahí, no se abre nada.
- **Pone la prioridad con datos.** Luz roja o menos del 30 % de la velocidad contratada es alta y tiene 4 horas de plazo.
- **Avisa si hay un corte en la zona**, en vez de hacer reiniciar el equipo al cliente.
- **Sabe cuándo correrse.** Si no entiende dos veces, o se lo piden, pasa la charla a una persona y se calla.
- **No duplica reclamos** y pregunta al cerrar: si el cliente dice que sigue igual, el ticket se reabre.

## Cómo está armado

| Archivo | Qué tiene |
| --- | --- |
| `bot/texto.py` | Pasa de lo que escribió el cliente a una intención, con puntajes |
| `bot/arboles.py` | Los pasos del diagnóstico, escritos como datos |
| `bot/motor.py` | Decide qué contestar. No sabe nada de WhatsApp |
| `bot/base.py` | Clientes, charlas y tickets, con SQL sobre SQLite |
| `bot/whatsapp.py` | Firma y formato de la API de WhatsApp Business |
| `bot/servidor.py` | Webhook y API de la mesa de ayuda, con FastAPI |
| `web/` | La demo, que carga ese mismo código con Pyodide |

El motor está separado del canal, y por eso las pruebas, la demo y el webhook usan exactamente lo mismo.

## Correrlo

```bash
python -m venv .venv
.venv\Scripts\activate          # en Linux o Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

Para ver la demo en tu computadora:

```bash
python armar_sitio.py
python -m http.server -d _sitio
```

## Conectarlo a WhatsApp

Hace falta una cuenta de desarrollador de Meta con WhatsApp Business. Definí estas variables:

| Variable | De dónde sale |
| --- | --- |
| `WHATSAPP_TOKEN` | Token de acceso de la app de Meta |
| `WHATSAPP_NUMERO_ID` | ID del número que envía |
| `WHATSAPP_SECRETO` | Clave secreta de la app, para validar la firma |
| `WHATSAPP_VERIFICACION` | Un texto que elegís vos y repetís en Meta |
| `CLAVE_MESA` | Clave para entrar a la API de tickets |

```bash
uvicorn --factory bot.servidor:desde_entorno
```

Después cargá `https://tu-dominio/webhook` en la configuración de Meta. La parte de WhatsApp está probada con avisos simulados; todavía no se conectó a un número real.

Fibra del Cerro y sus clientes son inventados.
