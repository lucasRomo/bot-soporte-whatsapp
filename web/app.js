// La página no decide nada: le pasa el texto a Python y dibuja lo que vuelve.
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const ARCHIVOS = ['__init__', 'texto', 'arboles', 'base', 'motor'];
const $ = (s) => document.querySelector(s);
const charla = $('#charla'), entrada = $('#entrada'), presencia = $('#presencia'), sugeridas = $('#sugeridas');
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
let py, abierto = null, conocidos = new Set(), ocupado = false;

const crear = (etiqueta, datos = {}, ...hijos) => {
  const el = Object.assign(document.createElement(etiqueta), datos);
  el.append(...hijos);
  return el;
};

// ---------- Chat ----------
function globo(texto, clase = '') {
  const el = crear('div', { className: 'globo ' + clase });
  if (clase === 'mesa-dice') el.append(crear('small', { textContent: 'Mesa de ayuda' }));
  el.append(texto);
  charla.append(el);
  charla.scrollTop = charla.scrollHeight;
  return el;
}

async function contestar(mensajes) {
  for (const m of mensajes) {
    presencia.textContent = 'escribiendo…';
    const puntos = globo('…', 'puntos');
    await espera(Math.min(350 + m.texto.length * 5, 1100));
    puntos.remove();
    globo(m.texto);
    if (m.botones.length) {
      charla.append(crear('div', { className: 'botones' }, ...m.botones.map((b) =>
        crear('button', { type: 'button', textContent: b, onclick: () => enviar(b) }))));
      charla.scrollTop = charla.scrollHeight;
    }
  }
  presencia.textContent = 'en línea';
}

async function enviar(texto) {
  texto = texto.trim();
  if (!texto || ocupado) return;
  ocupado = true;
  charla.querySelectorAll('.botones button').forEach((b) => { b.disabled = true; });
  sugeridas.replaceChildren();
  globo(texto, 'cliente');
  const r = JSON.parse(py.recibir(texto));
  pensar(r.traza);
  await contestar(r.mensajes);
  dibujarTickets();
  ocupado = false;
}

$('#escribir').addEventListener('submit', (e) => {
  e.preventDefault();
  if (ocupado) return;
  const texto = entrada.value;
  entrada.value = '';
  enviar(texto);
});

// ---------- Mesa de ayuda ----------
function pensar(traza) {
  $('#traza').replaceChildren(...traza.map((t, i) => {
    const li = crear('li', { textContent: t });
    li.style.setProperty('--i', i);
    return li;
  }));
}

function plazo(t) {
  if (t.estado === 'resuelto') return 'Resuelto';
  const min = Math.round((new Date(t.vence) - Date.now()) / 60000);
  const largo = Math.abs(min) >= 60 ? `${Math.round(Math.abs(min) / 60)} h` : `${Math.abs(min)} min`;
  return (t.estado === 'en curso' ? 'En curso, ' : '') + (min < 0 ? `venció hace ${largo}` : `quedan ${largo}`);
}

function detalle(t) {
  const mas = crear('div', { className: 'ticket__mas', id: `mas-${t.numero}` });
  if (t.recorrido.length) {
    mas.append(crear('ol', { className: 'pasos' }, ...t.recorrido.map((p) =>
      crear('li', {}, p.pregunta + ' ', crear('b', { textContent: p.respuesta })))));
  }
  if (t.con_persona && t.estado !== 'resuelto') {
    const campo = crear('input', { placeholder: `Contestale a ${t.nombre}`, maxLength: 300, required: true });
    campo.setAttribute('aria-label', `Contestale a ${t.nombre}`);
    mas.append(crear('form', { className: 'contestar', onsubmit: (e) => {
      e.preventDefault();
      py.contestar(t.telefono, campo.value);
      globo(campo.value, 'mesa-dice');
      campo.value = '';
    } }, campo, crear('button', { textContent: 'Enviar' })));
  }
  if (t.estado !== 'resuelto') {
    const acciones = crear('div', { className: 'acciones' });
    if (t.estado === 'nuevo') acciones.append(crear('button', { type: 'button', textContent: 'Tomar ticket', onclick: () => mover(t, 'en curso') }));
    acciones.append(crear('button', { type: 'button', className: 'otra', textContent: 'Marcar resuelto', onclick: () => mover(t, 'resuelto') }));
    mas.append(acciones);
  }
  return mas;
}

async function mover(t, estado) {
  if (ocupado) return;
  ocupado = true;
  const avisos = JSON.parse(py.mover(t.numero, estado));
  dibujarTickets();
  await contestar(avisos);
  ocupado = false;
}

function dibujarTickets() {
  const lista = JSON.parse(py.tickets());
  const nuevos = lista.filter((t) => conocidos.size && !conocidos.has(t.numero));
  if (nuevos.length) abierto = nuevos[0].numero;
  const enfocado = document.activeElement?.dataset?.numero;
  $('#tickets').replaceChildren(...lista.map((t) => {
    const fila = crear('button', { type: 'button', className: 'ticket__fila', onclick: () => {
      abierto = abierto === t.numero ? null : t.numero;
      dibujarTickets();
    } },
    crear('span', { className: 'luz' }),
    crear('span', { className: 'ticket__num', textContent: t.numero }),
    crear('span', { className: 'ticket__que' }, crear('b', { textContent: `${t.nombre}, ${t.zona}` }), crear('span', { textContent: t.detalle })),
    crear('span', { className: 'ticket__cuando' + (t.vencido ? ' vencido' : ''), textContent: plazo(t) }));
    fila.dataset.numero = t.numero;
    fila.setAttribute('aria-expanded', abierto === t.numero);
    fila.firstChild.setAttribute('role', 'img');
    fila.firstChild.setAttribute('aria-label', `Prioridad ${t.prioridad}`);
    const li = crear('li', { className: `ticket ${t.prioridad} ${t.estado === 'resuelto' ? 'resuelto' : ''} ${nuevos.includes(t) ? 'nuevo-aca' : ''}` }, fila);
    if (abierto === t.numero) li.append(detalle(t));
    return li;
  }));
  if (enfocado) $(`[data-numero="${enfocado}"]`)?.focus();
  conocidos = new Set(lista.map((t) => t.numero));
  const abiertos = lista.filter((t) => t.estado !== 'resuelto').length;
  $('#cuenta').textContent = abiertos ? `(${abiertos})` : '';
}

$('#corte').addEventListener('change', (e) => {
  py.corte(e.target.checked);
  pensar([e.target.checked ? 'Corte cargado en el Centro. Escribile que no tenés internet y mirá cómo cambia la respuesta.' : 'Se repuso el servicio en el Centro.']);
});

document.querySelectorAll('[data-ir]').forEach((b) => b.addEventListener('click', () => {
  document.body.dataset.vista = b.dataset.ir;
  document.querySelectorAll('[data-ir]').forEach((x) => x.setAttribute('aria-pressed', x === b));
}));

// ---------- Arranque ----------
async function arrancar() {
  const aviso = globo('Arrancando Python en tu navegador. Tarda unos segundos la primera vez.', 'puntos');
  try {
    const bajar = async (ruta) => {
      const r = await fetch(ruta);
      if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
      return r.text();
    };
    const [{ loadPyodide }, puente, ...codigo] = await Promise.all([
      import(PYODIDE + 'pyodide.mjs'), bajar('puente.py'), ...ARCHIVOS.map((a) => bajar(`bot/${a}.py`))]);
    const pyodide = await loadPyodide({ indexURL: PYODIDE });
    pyodide.FS.mkdir('bot');
    ARCHIVOS.forEach((a, i) => pyodide.FS.writeFile(`bot/${a}.py`, codigo[i]));
    pyodide.FS.writeFile('puente.py', puente);
    py = pyodide.pyimport('puente');
  } catch (error) {
    console.error(error);
    aviso.textContent = 'No se pudo cargar el bot. Revisá tu conexión y recargá la página.';
    presencia.textContent = 'sin conexión';
    return;
  }
  aviso.remove();
  presencia.textContent = 'en línea';
  document.querySelectorAll('#escribir :disabled, #corte').forEach((el) => { el.disabled = false; });
  dibujarTickets();
  sugeridas.append(...['no anda el intenet', 'me anda re lento', 'cuánto debo', 'quiero hablar con una persona'].map((s) =>
    crear('button', { type: 'button', textContent: s, onclick: () => enviar(s) })));
  document.body.dataset.listo = '1';
}
arrancar();
setInterval(() => { if (py && !ocupado && !$('.contestar input:focus')) dibujarTickets(); }, 60000);
