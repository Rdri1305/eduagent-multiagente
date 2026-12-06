import { createSession, getCatalog, getCourses, getHistory, setTeacherToken, teacherLogin } from "./apiClient.js";
import { icono } from "./iconos.js";
import { interpretar } from "./interpretar.js";
import { selectorCursos } from "./selectorCursos.js";
import { escapeHtml, getState, setState, subscribe } from "./state.js";
import { botonTema } from "./tema.js";
import "./validacion.js";
import { initPanelDocente } from "./vistas/docente.js";
import { initAvance } from "./vistas/avance.js";
import { initEstudiar } from "./vistas/estudiar.js";
import { initPracticar } from "./vistas/practicar.js";

const MATERIAS = [
  "Matemática", "Física", "Química", "Biología", "Historia", "Comunicación",
  "Inglés", "Economía", "Programación", "Estructuras de Datos",
];
const CLAVE = "eduagent.sesion";
const CLAVE_EJERCICIO = "eduagent.ejercicio";
const CLAVE_CUENTA = "eduagent.cuenta";
const CLAVE_DOCENTE = "eduagent.docente";
const app = document.getElementById("app");

// ---------- Avisos ----------
export function avisar(tipo, mensaje) {
  const caja = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = `toast ${tipo === "error" ? "error" : tipo === "success" ? "exito" : ""}`;
  el.setAttribute("role", tipo === "error" ? "alert" : "status");
  el.textContent = mensaje;
  caja.append(el);
  setTimeout(() => {
    el.classList.add("saliendo");
    el.addEventListener("animationend", () => el.remove(), { once: true });
    setTimeout(() => el.remove(), 600);
  }, tipo === "error" ? 7000 : 4000);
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
    if (err?.status === 401 && leer(CLAVE_DOCENTE)) {
      guardar(CLAVE_DOCENTE, null);
      setTeacherToken(null);
      avisar("error", "Tu sesión de docente venció. Vuelve a entrar con tu código.");
      bienvenida("docente");
      return;
    }
    avisar("error", err?.message || "Algo salió mal. Vuelve a intentar.");
  },
  ir: (vista) => mostrar(vista),
};

// ---------- Datos guardados en este navegador ----------
function leer(clave) {
  try {
    return JSON.parse(localStorage.getItem(clave));
  } catch {
    return null;
  }
}
function guardar(clave, valor) {
  try {
    if (valor) localStorage.setItem(clave, JSON.stringify(valor));
    else localStorage.removeItem(clave);
  } catch {
    // Sin almacenamiento: dura hasta recargar
  }
}
const leerSesion = () => leer(CLAVE);
function guardarSesion(sesion) {
  guardar(CLAVE, sesion);
  if (!sesion) guardar(CLAVE_EJERCICIO, null);
}
const leerCuenta = () => leer(CLAVE_CUENTA);
const guardarCuenta = (cuenta) => guardar(CLAVE_CUENTA, cuenta);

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
  const guardado = leer(CLAVE_EJERCICIO);
  return guardado?.activeExercise?.session_id === sesionId ? guardado : null;
}
subscribe((s, prev) => {
  if (s.activeExercise === prev.activeExercise && s.lastAttempt === prev.lastAttempt && s.lastHint === prev.lastHint) return;
  const { activeExercise, lastAttempt, lastHint } = s;
  if (activeExercise) guardar(CLAVE_EJERCICIO, { activeExercise, lastAttempt, lastHint });
});

// ---------- Resaltador que se desliza ----------
// Marca la opción elegida de un grupo (menú lateral o selector) y se mueve hacia la nueva.
function moverResaltador(grupo, elegido) {
  const marca = grupo?.querySelector(":scope > .marcador");
  if (!marca || !elegido) return;
  const g = grupo.getBoundingClientRect();
  const e = elegido.getBoundingClientRect();
  const primera = !marca.classList.contains("visible");
  if (primera) marca.style.transition = "none";
  marca.style.width = `${e.width}px`;
  marca.style.height = `${e.height}px`;
  marca.style.transform = `translate(${e.left - g.left + grupo.scrollLeft}px, ${e.top - g.top + grupo.scrollTop}px)`;
  marca.classList.add("visible");
  if (primera) requestAnimationFrame(() => (marca.style.transition = ""));
}
window.addEventListener("resize", () => {
  document.querySelectorAll(".con-marcador").forEach((g) => {
    moverResaltador(g, g.querySelector('[aria-current="page"], [aria-pressed="true"]'));
  });
});

// ---------- Bienvenida: estudiante o docente ----------
function portada() {
  return `
    <section class="portada" aria-label="Qué es EduAgent">
      <div class="marca">EduAgent</div>
      <h2 class="portada-titulo">Aprende a resolverlo tú.</h2>
      <p class="portada-texto">Un tutor para cualquier curso que te explica, te pone ejercicios y te corrige. No te da la respuesta de frente: te guía hasta que llegues.</p>
      <div class="demo" aria-hidden="true">
        <div class="demo-burbuja alumno">No sé cómo plantear la restricción de horas 😩</div>
        <div class="demo-burbuja tutor">¿Cuántas horas usa cada producto? Empieza por ahí.</div>
        <div class="demo-burbuja alumno">2x + 3y ≤ 100</div>
        <div class="demo-nota"><b>18</b><span>/20</span><small>¡Bien planteado!</small></div>
      </div>
      <ul class="portada-lista">
        <li>${icono.estudiar}<span><b>Explicaciones a tu ritmo</b> en el chat, con imágenes o tu pantalla.</span></li>
        <li>${icono.imagen}<span><b>Corrección al instante</b>, también de una foto de tu hoja.</span></li>
        <li>${icono.docente}<span><b>Tu profesor te ayuda</b> si te trabas tres veces.</span></li>
      </ul>
    </section>`;
}

async function bienvenida(rol = "estudiante") {
  destruirVistas();
  const cuenta = leerCuenta();
  app.innerHTML = `
    ${botonTema("btn btn-texto tema-flotante")}
    <main class="bienvenida">
      ${portada()}
      <div class="hoja entrada">
        <div class="selector con-marcador" role="group" aria-label="¿Cómo entras?">
          <span class="marcador" aria-hidden="true"></span>
          <button type="button" data-rol="estudiante" aria-pressed="${rol === "estudiante"}">${icono.estudiar}Soy estudiante</button>
          <button type="button" data-rol="docente" aria-pressed="${rol === "docente"}">${icono.docente}Soy docente</button>
        </div>

        <form id="form-inicio" class="formulario" novalidate ${rol === "estudiante" ? "" : "hidden"}>
          <div>
            <h1>${cuenta?.student_name ? `Hola de nuevo, ${escapeHtml(cuenta.student_name.split(" ")[0])}` : "¿Qué vas a estudiar hoy?"}</h1>
            <p class="intro">${cuenta?.student_name ? "Elige tu curso y sigue donde te quedaste." : "Regístrate con tu correo: tu avance queda guardado para la próxima vez."}</p>
          </div>
          <div class="dos-campos">
            <div class="campo">
              <label for="nombre">Tu nombre</label>
              <input id="nombre" type="text" autocomplete="name" required minlength="2" maxlength="120" value="${escapeHtml(cuenta?.student_name || "")}" />
            </div>
            <div class="campo">
              <label for="correo">Tu correo</label>
              <input id="correo" type="email" autocomplete="email" required value="${escapeHtml(cuenta?.student_email || "")}" />
            </div>
          </div>
          <div class="campo">
            <label for="materia">Tu curso</label>
            <div class="opciones" id="materias"><span class="cargando-texto">Cargando cursos...</span></div>
            <input id="materia" type="text" required minlength="2" maxlength="80" placeholder="O escribe otro curso" />
            <div class="eleccion" id="eleccion-materia" hidden></div>
          </div>
          <div class="campo">
            <label id="nivel-etiqueta">¿Cómo te sientes con el curso?</label>
            <div class="opciones" role="group" aria-labelledby="nivel-etiqueta" id="niveles">
              <button type="button" class="opcion" data-nivel="basico" aria-pressed="true">Recién empiezo</button>
              <button type="button" class="opcion" data-nivel="intermedio" aria-pressed="false">Lo voy entendiendo</button>
              <button type="button" class="opcion" data-nivel="avanzado" aria-pressed="false">Lo domino</button>
            </div>
          </div>
          <button class="btn btn-tinta btn-grande" type="submit">Empezar a estudiar ${icono.flecha}</button>
        </form>

        <form id="form-docente" class="formulario" novalidate ${rol === "docente" ? "" : "hidden"}>
          <div>
            <h1>Panel del docente</h1>
            <p class="intro">Ve cómo avanzan los alumnos de tus cursos y ayuda a quien se trabó.</p>
          </div>
          <div class="dos-campos">
            <div class="campo">
              <label for="d-nombre">Tu nombre</label>
              <input id="d-nombre" type="text" autocomplete="name" required minlength="2" maxlength="120" />
            </div>
            <div class="campo">
              <label for="d-correo">Tu correo</label>
              <input id="d-correo" type="email" autocomplete="email" required />
            </div>
          </div>
          <div class="campo">
            <label for="d-curso">Cursos que enseñas</label>
            <div id="d-cursos"></div>
            <small>Solo verás a los alumnos de estos cursos. Si ya entraste antes, puedes dejarlo vacío.</small>
          </div>
          <div class="campo">
            <label for="d-codigo">Código de docente</label>
            <div class="con-boton">
              <input id="d-codigo" type="password" autocomplete="off" required maxlength="100" />
              <button type="button" class="btn btn-texto" id="ver-codigo" aria-pressed="false">Mostrar</button>
            </div>
            <small>Te lo da tu institución. Los alumnos no lo tienen.</small>
          </div>
          <button class="btn btn-tinta btn-grande" type="submit">${icono.llave}Entrar al panel</button>
        </form>
      </div>
    </main>`;

  const selector = app.querySelector(".selector");
  requestAnimationFrame(() => moverResaltador(selector, selector.querySelector('[aria-pressed="true"]')));
  selector.addEventListener("click", (e) => {
    const b = e.target.closest("[data-rol]");
    if (!b || b.getAttribute("aria-pressed") === "true") return;
    selector.querySelectorAll("[data-rol]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    moverResaltador(selector, b);
    const docente = b.dataset.rol === "docente";
    app.querySelector(docente ? "#form-inicio" : "#form-docente").hidden = true;
    const entra = app.querySelector(docente ? "#form-docente" : "#form-inicio");
    entra.hidden = false;
    entra.querySelector("input")?.focus();
  });

  // --- Cursos que dictan los profesores ---
  let catalogo = [];
  const listaMaterias = app.querySelector("#materias");
  const materia = app.querySelector("#materia");
  const cursosDocente = selectorCursos(app.querySelector("#d-cursos"), { id: "d-curso" });
  getCatalog()
    .then((r) => (catalogo = r.courses || []))
    .catch(() => {})
    .finally(() => {
      const lista = catalogo.length ? catalogo : MATERIAS;
      listaMaterias.innerHTML = lista.map((m) => `<button type="button" class="opcion" data-materia="${escapeHtml(m)}">${escapeHtml(m)}</button>`).join("");
      if (catalogo.length) listaMaterias.insertAdjacentHTML("afterbegin", `<span class="opciones-titulo">Cursos de tus profesores</span>`);
      cursosDocente.setCatalogo(catalogo);
    });

  // --- Estudiante ---
  let nivel = "basico";
  const form = app.querySelector("#form-inicio");
  listaMaterias.addEventListener("click", (e) => {
    const b = e.target.closest("[data-materia]");
    if (!b) return;
    materia.value = b.dataset.materia;
    form.querySelector("#eleccion-materia").hidden = true;
    listaMaterias.querySelectorAll("[data-materia]").forEach((x) => x.classList.toggle("elegida", x === b));
  });
  materia.addEventListener("input", () => listaMaterias.querySelectorAll(".elegida").forEach((x) => x.classList.remove("elegida")));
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
    if (!materia.value.trim()) {
      materia.setCustomValidity("Elige uno de los cursos o escribe el tuyo.");
      materia.reportValidity();
      materia.setCustomValidity("");
      return;
    }
    for (const campo of [nombre, correo, materia]) {
      if (!campo.checkValidity()) return campo.reportValidity();
    }
    const boton = form.querySelector('button[type="submit"]');
    const textoBoton = boton.innerHTML;
    cargando(boton, "Revisando el curso...");
    try {
      const elegida = await interpretar(materia.value.trim(), {
        tipo: "materia",
        caja: form.querySelector("#eleccion-materia"),
      });
      if (!elegida) {
        materia.select();
        return listo(boton, textoBoton);
      }
      materia.value = elegida.valor;
      cargando(boton, "Preparando tu cuaderno...");
      await entrar({
        nombre: nombre.value.trim(),
        correo: correo.value.trim(),
        materia: elegida.valor,
        nivel,
        corregida: elegida.corregido,
      });
    } catch (err) {
      ctx.onError(err);
      listo(boton, textoBoton);
    }
  });

  // --- Docente ---
  const fd = app.querySelector("#form-docente");
  const codigo = fd.querySelector("#d-codigo");
  fd.querySelector("#ver-codigo").addEventListener("click", (e) => {
    const ver = codigo.type === "password";
    codigo.type = ver ? "text" : "password";
    e.currentTarget.textContent = ver ? "Ocultar" : "Mostrar";
    e.currentTarget.setAttribute("aria-pressed", String(ver));
  });
  fd.addEventListener("submit", async (e) => {
    e.preventDefault();
    const campos = ["#d-nombre", "#d-correo", "#d-codigo"].map((s) => fd.querySelector(s));
    for (const campo of campos) {
      if (!campo.checkValidity()) return campo.reportValidity();
    }
    const boton = fd.querySelector('button[type="submit"]');
    cargando(boton, "Comprobando tu código...");
    try {
      // Si dejó un curso escrito sin presionar Enter, también se agrega
      if (cursosDocente.pendiente()) await cursosDocente.agregarPendiente();
      const docente = await teacherLogin({
        name: campos[0].value.trim(),
        email: campos[1].value.trim(),
        access_code: campos[2].value,
        courses: cursosDocente.valores(),
      });
      guardar(CLAVE_DOCENTE, docente);
      iniciarDocente(docente);
    } catch (err) {
      if (err?.status === 401) {
        codigo.select();
        codigo.closest(".campo").classList.add("sacudir");
        setTimeout(() => codigo.closest(".campo")?.classList.remove("sacudir"), 500);
      }
      ctx.onError(err);
      listo(boton, `${icono.llave}Entrar al panel`);
    }
  });
}

function cargando(boton, texto) {
  boton.disabled = true;
  boton.innerHTML = `<span class="girando" aria-hidden="true"></span>${escapeHtml(texto)}`;
}
function listo(boton, html) {
  boton.disabled = false;
  boton.innerHTML = html;
}

// ---------- Aplicación del estudiante ----------
const vistas = {};
function mostrar(nombre) {
  setState({ view: nombre });
  for (const [clave, vista] of Object.entries(vistas)) {
    const visible = clave === nombre;
    if (visible && vista.el.hidden) {
      vista.el.hidden = false;
      vista.el.classList.remove("aparecer");
      void vista.el.offsetWidth; // Reinicia la animación de entrada
      vista.el.classList.add("aparecer");
    } else if (!visible) {
      vista.el.hidden = true;
    }
  }
  const nav = app.querySelector(".nav");
  nav?.querySelectorAll("button[data-vista]").forEach((b) => {
    if (b.dataset.vista === nombre) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  moverResaltador(nav, nav?.querySelector('[aria-current="page"]'));
  vistas[nombre].mostrar?.();
}

function destruirVistas() {
  for (const clave of Object.keys(vistas)) {
    vistas[clave].destruir?.();
    delete vistas[clave];
  }
}

function riel({ nombre, detalle, nav, pie }) {
  return `
    <aside class="riel">
      <div class="marca">EduAgent</div>
      <div class="estudiante">
        <span class="avatar" aria-hidden="true">${escapeHtml((nombre || "?").trim().charAt(0).toUpperCase())}</span>
        <div><strong>${escapeHtml(nombre)}</strong><span>${escapeHtml(detalle)}</span></div>
      </div>
      <nav class="nav con-marcador" aria-label="Secciones">
        <span class="marcador" aria-hidden="true"></span>
        ${nav}
      </nav>
      <div class="pie">${pie}</div>
    </aside>`;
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
      ${riel({
        nombre: sesion.student_name || "Estudiante",
        detalle: sesion.course,
        nav: `<button type="button" data-vista="estudiar">${icono.estudiar}<span>Estudiar</span></button>
              <button type="button" data-vista="practicar">${icono.practicar}<span>Practicar</span></button>
              <button type="button" data-vista="avance">${icono.actividad}<span>Mi avance</span></button>`,
        pie: `<button type="button" class="btn btn-borde" id="cambiar" title="Cambiar de materia">${icono.materias}<span>Cambiar de materia</span></button>
              ${botonTema()}`,
      })}
      <main class="contenido">
        <section id="vista-estudiar"></section>
        <section id="vista-practicar" hidden></section>
        <section id="vista-avance" hidden></section>
      </main>
    </div>
    <dialog class="hoja dialogo" id="dialogo-materias" aria-labelledby="titulo-materias"></dialog>`;

  vistas.estudiar = { el: app.querySelector("#vista-estudiar") };
  vistas.practicar = { el: app.querySelector("#vista-practicar") };
  vistas.avance = { el: app.querySelector("#vista-avance") };
  Object.assign(vistas.estudiar, initEstudiar(vistas.estudiar.el, ctx));
  Object.assign(vistas.practicar, initPracticar(vistas.practicar.el, ctx));
  Object.assign(vistas.avance, initAvance(vistas.avance.el, ctx));

  app.querySelector(".nav").addEventListener("click", (e) => {
    const b = e.target.closest("[data-vista]");
    if (b) mostrar(b.dataset.vista);
  });
  app.querySelector("#cambiar").addEventListener("click", abrirMaterias);
  vistas.estudiar.el.hidden = true;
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

// ---------- Aplicación del docente ----------
function iniciarDocente(docente) {
  destruirVistas();
  setTeacherToken(docente.token);
  app.innerHTML = `
    <div class="app">
      ${riel({
        nombre: docente.name,
        detalle: "Docente",
        nav: `<button type="button" data-seccion="ayuda">${icono.ayuda}<span>Necesitan tu ayuda</span><b class="contador" id="contador-ayuda" hidden></b></button>
              <button type="button" data-seccion="alumnos">${icono.alumnos}<span>Tus alumnos</span></button>
              <button type="button" data-seccion="actividad">${icono.actividad}<span>Qué hizo la IA</span></button>`,
        pie: `${botonTema()}
              <button type="button" class="btn btn-texto" id="salir-docente">${icono.salir}<span>Cerrar sesión</span></button>`,
      })}
      <main class="contenido"><section id="vista-docente"></section></main>
    </div>`;

  const nav = app.querySelector(".nav");
  const panel = initPanelDocente(app.querySelector("#vista-docente"), ctx, docente, {
    alCambiarCursos: (courses) => guardar(CLAVE_DOCENTE, { ...docente, courses }),
    alContar: (n) => {
      const c = app.querySelector("#contador-ayuda");
      c.hidden = !n;
      c.textContent = n;
    },
  });
  vistas.docente = { el: app.querySelector("#vista-docente"), destruir: panel.destruir };

  function irA(seccion) {
    nav.querySelectorAll("[data-seccion]").forEach((b) => {
      if (b.dataset.seccion === seccion) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    moverResaltador(nav, nav.querySelector('[aria-current="page"]'));
    panel.mostrarSeccion(seccion);
  }
  nav.addEventListener("click", (e) => {
    const b = e.target.closest("[data-seccion]");
    if (b) irA(b.dataset.seccion);
  });
  app.querySelector("#salir-docente").addEventListener("click", () => {
    guardar(CLAVE_DOCENTE, null);
    setTeacherToken(null);
    bienvenida("docente");
  });
  irA("ayuda");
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

  const cerrar = () => {
    dialogo.classList.add("cerrando");
    setTimeout(() => {
      dialogo.classList.remove("cerrando");
      dialogo.close();
    }, 160);
  };
  dialogo.querySelector("[data-cerrar]").addEventListener("click", cerrar);
  dialogo.addEventListener("click", (e) => e.target === dialogo && cerrar());
  dialogo.querySelector("#salir").addEventListener("click", () => {
    dialogo.close();
    salir();
  });

  async function cambiarA(materia, corregida = false) {
    if (!correo) {
      // Sesión antigua sin correo guardado: se vuelve a entrar con el correo
      dialogo.close();
      return salir();
    }
    await entrar({ nombre: sesion.student_name, correo, materia, nivel: sesion.current_difficulty, corregida });
  }

  const lista = dialogo.querySelector("#mis-materias");
  try {
    const cursos = await getCourses(sesion.student_id);
    lista.innerHTML = cursos
      .map((c, i) => {
        const actual = c.session_id === sesion.session_id;
        const avance = c.exercises
          ? `${c.exercises} ${c.exercises === 1 ? "ejercicio" : "ejercicios"}, ${c.solved} ${c.solved === 1 ? "resuelto" : "resueltos"}${c.last_topic ? `. Último tema: ${escapeHtml(c.last_topic)}` : ""}`
          : "Aún sin ejercicios";
        return `<li style="--i:${i}"><button type="button" data-curso="${escapeHtml(c.course)}" ${actual ? 'aria-current="true"' : ""}>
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
    cargando(boton, "Revisando...");
    try {
      const elegida = await interpretar(campo.value.trim(), { tipo: "materia", caja: form.querySelector("#eleccion-otra") });
      if (!elegida) {
        campo.select();
        return listo(boton, "Empezar");
      }
      await cambiarA(elegida.valor, elegida.corregido);
    } catch (err) {
      ctx.onError(err);
      listo(boton, "Empezar");
    }
  });
}

// ---------- Arranque ----------
const docenteGuardado = leer(CLAVE_DOCENTE);
const guardada = leerSesion();
if (docenteGuardado?.token) iniciarDocente(docenteGuardado);
else if (guardada?.session_id) iniciarApp(guardada);
else bienvenida();
