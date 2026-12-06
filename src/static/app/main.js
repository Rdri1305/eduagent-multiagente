import { createSession, getCourses, getHistory } from "./apiClient.js";
import { icono } from "./iconos.js";
import { interpretar } from "./interpretar.js";
import { escapeHtml, getState, setState, subscribe } from "./state.js";
import { botonTema } from "./tema.js";
import "./validacion.js";
import { initDocente } from "./vistas/docente.js";
import { initEstudiar } from "./vistas/estudiar.js";
import { initPracticar } from "./vistas/practicar.js";

const MATERIAS = [
  "Matemática", "Física", "Química", "Biología", "Historia", "Comunicación",
  "Inglés", "Economía", "Programación", "Estructuras de Datos",
];
const CLAVE = "eduagent.sesion";
const CLAVE_EJERCICIO = "eduagent.ejercicio";
const CLAVE_CUENTA = "eduagent.cuenta";
const app = document.getElementById("app");

// ---------- Avisos ----------
export function avisar(tipo, mensaje) {
  const caja = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = `toast ${tipo === "error" ? "error" : tipo === "success" ? "exito" : ""}`;
  el.textContent = mensaje;
  caja.append(el);
  setTimeout(() => el.remove(), tipo === "error" ? 7000 : 4000);
}
const ctx = {
  onNotify: (tipo, mensaje) => avisar(tipo, mensaje),
  onError: (err) => {
    if (err?.errorCode === "SESSION_NOT_FOUND") {
      // La sesión guardada en el navegador ya no existe en el servidor (por ejemplo, se borró la base)
      guardarSesion(null);
      avisar("error", "Tu sesión anterior ya no existe. Empieza una nueva.");
      bienvenida();
      return;
    }
    avisar("error", err?.message || "Algo salió mal. Vuelve a intentar.");
  },
  ir: (vista) => mostrar(vista),
};

// ---------- Sesión guardada en este navegador ----------
function leerSesion() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE));
  } catch {
    return null;
  }
}
function guardarSesion(sesion) {
  try {
    if (sesion) localStorage.setItem(CLAVE, JSON.stringify(sesion));
    else {
      localStorage.removeItem(CLAVE);
      localStorage.removeItem(CLAVE_EJERCICIO);
    }
  } catch {
    // Sin almacenamiento: la sesión dura hasta recargar
  }
}

// La cuenta (nombre y correo) se recuerda para cambiar de materia sin volver a escribirlos.
function leerCuenta() {
  try {
    return JSON.parse(localStorage.getItem(CLAVE_CUENTA));
  } catch {
    return null;
  }
}
function guardarCuenta(cuenta) {
  try {
    if (cuenta) localStorage.setItem(CLAVE_CUENTA, JSON.stringify(cuenta));
    else localStorage.removeItem(CLAVE_CUENTA);
  } catch {
    // Sin almacenamiento
  }
}

// Empieza o retoma una materia. Si ya la estudió, el servidor devuelve esa sesión con su avance.
async function entrar({ nombre, correo, materia, nivel = "basico", corregida = false }) {
  const sesion = await createSession({
    student_name: nombre,
    student_email: correo,
    course: materia,
    initial_difficulty: nivel,
  });
  sesion.student_name = sesion.student_name || nombre;
  sesion.student_email = correo;
  guardarCuenta({ student_id: sesion.student_id, student_name: sesion.student_name, student_email: correo });
  guardarSesion(sesion);
  iniciarApp(sesion);
  if (sesion.resumed) avisar("success", `Seguimos con ${sesion.course} donde lo dejaste.`);
  else if (corregida) avisar("info", `Entendí: ${sesion.course}`);
}

// El ejercicio en curso también sobrevive a una recarga de la página.
function leerEjercicio(sesionId) {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_EJERCICIO));
    return guardado?.activeExercise?.session_id === sesionId ? guardado : null;
  } catch {
    return null;
  }
}
subscribe((s, prev) => {
  if (s.activeExercise === prev.activeExercise && s.lastAttempt === prev.lastAttempt && s.lastHint === prev.lastHint) return;
  try {
    const { activeExercise, lastAttempt, lastHint } = s;
    if (activeExercise) localStorage.setItem(CLAVE_EJERCICIO, JSON.stringify({ activeExercise, lastAttempt, lastHint }));
  } catch {
    // Sin almacenamiento: no pasa nada
  }
});

// ---------- Bienvenida ----------
function bienvenida() {
  let nivel = "basico";
  const cuenta = leerCuenta();
  destruirVistas();
  app.innerHTML = `
    ${botonTema("btn btn-texto tema-flotante")}
    <main class="bienvenida">
      <form class="hoja" id="form-inicio" novalidate>
        <div>
          <div class="marca">EduAgent</div>
          <h1>¿Qué vas a estudiar hoy?</h1>
        </div>
        <p class="intro">Te explico los temas, te pongo ejercicios y te doy pistas hasta que lo entiendas.</p>
        <div class="dos-campos">
          <div class="campo">
            <label for="nombre">Tu nombre</label>
            <input id="nombre" type="text" autocomplete="given-name" required minlength="2" maxlength="120" value="${escapeHtml(cuenta?.student_name || "")}" />
          </div>
          <div class="campo">
            <label for="correo">Tu correo</label>
            <input id="correo" type="email" autocomplete="email" required value="${escapeHtml(cuenta?.student_email || "")}" />
          </div>
        </div>
        <div class="campo">
          <label for="materia">Materia o curso</label>
          <input id="materia" type="text" required minlength="2" maxlength="80" placeholder="Por ejemplo: Química, Historia del Perú, Cálculo" />
          <div class="eleccion" id="eleccion-materia" hidden></div>
          <div class="opciones" id="materias">
            ${MATERIAS.map((m) => `<button type="button" class="opcion" data-materia="${m}">${m}</button>`).join("")}
          </div>
        </div>
        <div class="campo">
          <label id="nivel-etiqueta">Nivel</label>
          <div class="opciones" role="group" aria-labelledby="nivel-etiqueta" id="niveles">
            <button type="button" class="opcion" data-nivel="basico" aria-pressed="true">Básico</button>
            <button type="button" class="opcion" data-nivel="intermedio" aria-pressed="false">Intermedio</button>
            <button type="button" class="opcion" data-nivel="avanzado" aria-pressed="false">Avanzado</button>
          </div>
        </div>
        <button class="btn btn-tinta" type="submit">Empezar</button>
      </form>
    </main>`;

  const form = app.querySelector("#form-inicio");
  const materia = form.querySelector("#materia");
  form.querySelector("#materias").addEventListener("click", (e) => {
    const b = e.target.closest("[data-materia]");
    if (b) materia.value = b.dataset.materia;
  });
  form.querySelector("#niveles").addEventListener("click", (e) => {
    const b = e.target.closest("[data-nivel]");
    if (!b) return;
    nivel = b.dataset.nivel;
    form.querySelectorAll("[data-nivel]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const nombre = form.querySelector("#nombre");
    const correo = form.querySelector("#correo");
    for (const campo of [nombre, correo, materia]) {
      if (!campo.checkValidity()) {
        campo.reportValidity();
        return;
      }
    }
    const boton = form.querySelector('button[type="submit"]');
    boton.disabled = true;
    boton.textContent = "Revisando la materia...";
    try {
      const elegida = await interpretar(materia.value.trim(), {
        tipo: "materia",
        caja: form.querySelector("#eleccion-materia"),
      });
      materia.value = elegida.valor;
      boton.textContent = "Preparando tu cuaderno...";
      await entrar({
        nombre: nombre.value.trim(),
        correo: correo.value.trim(),
        materia: elegida.valor,
        nivel,
        corregida: elegida.corregido,
      });
    } catch (err) {
      ctx.onError(err);
      boton.disabled = false;
      boton.textContent = "Empezar";
    }
  });
}

// ---------- Aplicación ----------
const vistas = {};
function mostrar(nombre) {
  setState({ view: nombre });
  for (const [clave, vista] of Object.entries(vistas)) vista.el.hidden = clave !== nombre;
  app.querySelectorAll(".nav button").forEach((b) => {
    if (b.dataset.vista === nombre) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  vistas[nombre].mostrar?.();
}

function destruirVistas() {
  for (const clave of Object.keys(vistas)) {
    vistas[clave].destruir?.();
    delete vistas[clave];
  }
}

function iniciarApp(sesion) {
  destruirVistas();
  const ejercicio = leerEjercicio(sesion.session_id);
  setState({
    session: sesion,
    exercises: [],
    activeExercise: ejercicio?.activeExercise || null,
    lastAttempt: ejercicio?.lastAttempt || null,
    lastHint: ejercicio?.lastHint || null,
  });
  app.innerHTML = `
    <div class="app">
      <aside class="riel">
        <div class="marca">EduAgent</div>
        <div class="estudiante">
          <strong>${escapeHtml(sesion.student_name || "Estudiante")}</strong>
          <span>${escapeHtml(sesion.course)}</span>
        </div>
        <nav class="nav" aria-label="Secciones">
          <button type="button" data-vista="estudiar">${icono.estudiar}<span>Estudiar</span></button>
          <button type="button" data-vista="practicar">${icono.practicar}<span>Practicar</span></button>
          <button type="button" data-vista="docente">${icono.docente}<span>Docente</span></button>
        </nav>
        <div class="pie">
          <button type="button" class="btn btn-borde" id="cambiar" title="Cambiar de materia">${icono.materias}<span>Cambiar de materia</span></button>
          ${botonTema()}
        </div>
      </aside>
      <main class="contenido">
        <section id="vista-estudiar"></section>
        <section id="vista-practicar" hidden></section>
        <section id="vista-docente" hidden></section>
      </main>
    </div>
    <dialog class="hoja dialogo" id="dialogo-materias" aria-labelledby="titulo-materias"></dialog>`;

  vistas.estudiar = { el: app.querySelector("#vista-estudiar") };
  vistas.practicar = { el: app.querySelector("#vista-practicar") };
  vistas.docente = { el: app.querySelector("#vista-docente") };
  Object.assign(vistas.estudiar, initEstudiar(vistas.estudiar.el, ctx));
  Object.assign(vistas.practicar, initPracticar(vistas.practicar.el, ctx));
  Object.assign(vistas.docente, initDocente(vistas.docente.el, ctx));

  app.querySelector(".nav").addEventListener("click", (e) => {
    const b = e.target.closest("[data-vista]");
    if (b) mostrar(b.dataset.vista);
  });
  app.querySelector("#cambiar").addEventListener("click", abrirMaterias);
  mostrar("estudiar");
  cargarProgreso(sesion);
}

// Trae del servidor la conversación y los ejercicios guardados de esta materia.
async function cargarProgreso(sesion) {
  try {
    const h = await getHistory(sesion.session_id);
    if (getState().session?.session_id !== sesion.session_id) return;
    vistas.estudiar?.cargar?.(h.messages);
    const local = getState().activeExercise;
    const delServidor = local && h.exercises.find((e) => e.exercise_id === local.exercise_id);
    const enCurso = [...h.exercises].reverse().find((e) => e.status === "ACTIVE");
    setState({ exercises: h.exercises });
    if (delServidor) setState({ activeExercise: delServidor });
    else if (!local && enCurso) setState({ activeExercise: enCurso, lastAttempt: null, lastHint: null });
  } catch (err) {
    if (err?.errorCode === "SESSION_NOT_FOUND") ctx.onError(err);
  }
}

// ---------- Cambiar de materia sin cerrar sesión ----------
function salir() {
  guardarSesion(null);
  guardarCuenta(null);
  setState({ session: null, activeExercise: null, lastAttempt: null, lastHint: null, exercises: [] });
  bienvenida();
}

async function abrirMaterias() {
  const sesion = getState().session;
  const dialogo = app.querySelector("#dialogo-materias");
  const cuenta = leerCuenta();
  const correo = sesion.student_email || cuenta?.student_email;
  dialogo.innerHTML = `
    <div class="dialogo-cabeza">
      <div>
        <h2 id="titulo-materias">Tus materias</h2>
        <p>Elige una para seguir donde te quedaste, o empieza otra.</p>
      </div>
      <button type="button" class="btn btn-texto cerrar" data-cerrar aria-label="Cerrar">×</button>
    </div>
    <ul class="mis-materias" id="mis-materias"><li class="vacio" style="padding:1rem">Cargando tus materias...</li></ul>
    <form class="otra-materia" id="form-otra" novalidate>
      <label for="otra">Otra materia</label>
      <div class="fila">
        <input id="otra" type="text" required minlength="2" maxlength="80" placeholder="Por ejemplo: Biología, Álgebra, Inglés" />
        <button type="submit" class="btn btn-tinta">Empezar</button>
      </div>
      <div class="eleccion" id="eleccion-otra" hidden></div>
    </form>
    <button type="button" class="btn btn-texto salir" id="salir">${icono.salir}Cerrar sesión</button>`;
  dialogo.showModal();

  const cerrar = () => dialogo.close();
  dialogo.querySelector("[data-cerrar]").addEventListener("click", cerrar);
  dialogo.addEventListener("click", (e) => e.target === dialogo && cerrar());
  dialogo.querySelector("#salir").addEventListener("click", () => {
    cerrar();
    salir();
  });

  async function cambiarA(materia, corregida = false) {
    if (!correo) {
      // Sesión antigua sin correo guardado: se vuelve a entrar con el correo
      cerrar();
      return salir();
    }
    await entrar({ nombre: sesion.student_name, correo, materia, nivel: sesion.current_difficulty, corregida });
  }

  const lista = dialogo.querySelector("#mis-materias");
  try {
    const cursos = await getCourses(sesion.student_id);
    lista.innerHTML = cursos
      .map((c) => {
        const actual = c.session_id === sesion.session_id;
        const avance = c.exercises
          ? `${c.exercises} ${c.exercises === 1 ? "ejercicio" : "ejercicios"}, ${c.solved} ${c.solved === 1 ? "resuelto" : "resueltos"}${c.last_topic ? `. Último tema: ${escapeHtml(c.last_topic)}` : ""}`
          : "Aún sin ejercicios";
        return `<li><button type="button" data-curso="${escapeHtml(c.course)}" ${actual ? 'aria-current="true"' : ""}>
          <strong>${escapeHtml(c.course)}${actual ? " (ahora)" : ""}</strong><span>${avance}</span></button></li>`;
      })
      .join("");
  } catch (err) {
    lista.innerHTML = `<li class="vacio" style="padding:1rem">No se pudieron cargar tus materias.</li>`;
  }
  lista.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-curso]");
    if (!b) return;
    if (b.getAttribute("aria-current") === "true") return cerrar();
    b.disabled = true;
    try {
      await cambiarA(b.dataset.curso);
    } catch (err) {
      b.disabled = false;
      ctx.onError(err);
    }
  });

  const form = dialogo.querySelector("#form-otra");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const campo = form.querySelector("#otra");
    if (!campo.checkValidity()) return campo.reportValidity();
    const boton = form.querySelector('button[type="submit"]');
    boton.disabled = true;
    boton.textContent = "Revisando...";
    try {
      const elegida = await interpretar(campo.value.trim(), { tipo: "materia", caja: form.querySelector("#eleccion-otra") });
      await cambiarA(elegida.valor, elegida.corregido);
    } catch (err) {
      ctx.onError(err);
      boton.disabled = false;
      boton.textContent = "Empezar";
    }
  });
}

const guardada = leerSesion();
if (guardada?.session_id) iniciarApp(guardada);
else bienvenida();

