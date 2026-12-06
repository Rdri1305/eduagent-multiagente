import { createSession } from "./apiClient.js";
import { icono } from "./iconos.js";
import { interpretar } from "./interpretar.js";
import { escapeHtml, setState, subscribe } from "./state.js";
import { initDocente } from "./vistas/docente.js";
import { initEstudiar } from "./vistas/estudiar.js";
import { initPracticar } from "./vistas/practicar.js";

const MATERIAS = [
  "Matemática", "Física", "Química", "Biología", "Historia", "Comunicación",
  "Inglés", "Economía", "Programación", "Estructuras de Datos",
];
const CLAVE = "eduagent.sesion";
const CLAVE_EJERCICIO = "eduagent.ejercicio";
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
  app.innerHTML = `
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
            <input id="nombre" type="text" autocomplete="given-name" required minlength="2" maxlength="120" />
          </div>
          <div class="campo">
            <label for="correo">Tu correo</label>
            <input id="correo" type="email" autocomplete="email" required />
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
      const sesion = await createSession({
        student_name: nombre.value.trim(),
        student_email: correo.value.trim(),
        course: elegida.valor,
        initial_difficulty: nivel,
      });
      if (elegida.corregido) avisar("info", `Entendí: ${elegida.valor}`);
      sesion.student_name = nombre.value.trim();
      guardarSesion(sesion);
      iniciarApp(sesion);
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

function iniciarApp(sesion) {
  const ejercicio = leerEjercicio(sesion.session_id);
  setState({
    session: sesion,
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
          <button type="button" class="btn btn-texto" id="salir">${icono.salir}Cambiar de materia</button>
        </div>
      </aside>
      <main class="contenido">
        <section id="vista-estudiar"></section>
        <section id="vista-practicar" hidden></section>
        <section id="vista-docente" hidden></section>
      </main>
    </div>`;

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
  app.querySelector("#salir").addEventListener("click", () => {
    guardarSesion(null);
    setState({ session: null });
    bienvenida();
  });
  mostrar("estudiar");
}

const guardada = leerSesion();
if (guardada?.session_id) iniciarApp(guardada);
else bienvenida();

