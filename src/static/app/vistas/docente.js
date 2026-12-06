import { checkHealth, getAudit, getCatalog, getTeacherMe, resolveEscalation, selectProvider, updateTeacherCourses } from "../apiClient.js";
import { selectorCursos } from "../selectorCursos.js";
import { icono } from "../iconos.js";
import { escapeHtml } from "../state.js";

// Qué hizo cada agente, dicho en palabras simples
const ACCIONES = {
  asistente: { texto: "respondió una pregunta en el chat", tipo: "chat", icono: "chat" },
  generador: { texto: "creó un ejercicio", tipo: "ejercicios", icono: "practicar" },
  verificador: { texto: "corrigió una respuesta", tipo: "correcciones", icono: "corregir" },
  tutor: { texto: "dio una pista", tipo: "pistas", icono: "pista" },
  orquestador: { texto: "coordinó a los agentes", tipo: "ejercicios", icono: "engranaje" },
  input_guard: { texto: "bloqueó un intento de engañar a la IA", tipo: "seguridad", icono: "escudo" },
};
const AGENTE = {
  asistente: "Asistente",
  generador: "Generador",
  verificador: "Verificador",
  tutor: "Tutor",
  orquestador: "Orquestador",
  input_guard: "filtro de seguridad",
};
const RESULTADO = {
  SUCCESS: ["Bien", "ok"],
  FALLBACK_MODEL: ["Bien, con el modelo de respaldo", "ok"],
  RETRY_FORMAT: ["Bien, al segundo intento", "ok"],
  REJECTED_GUARD: ["Bloqueado", "seguridad"],
  ERROR_TIMEOUT: ["La IA no respondió a tiempo", "error"],
  ERROR_429: ["Límite de uso de la IA", "error"],
  ERROR_SCHEMA: ["La IA respondió mal", "error"],
};
const FILTROS = [
  ["todo", "Todo"],
  ["chat", "Chat"],
  ["ejercicios", "Ejercicios"],
  ["correcciones", "Correcciones"],
  ["pistas", "Pistas"],
  ["seguridad", "Seguridad"],
];

const nota20 = (score) => Math.round(score / 5);
const inicial = (nombre) => escapeHtml((nombre || "?").trim().charAt(0).toUpperCase());

function haceCuanto(fecha) {
  const seg = Math.max(0, (Date.now() - new Date(fecha).getTime()) / 1000);
  if (seg < 60) return "hace un momento";
  if (seg < 3600) return `hace ${Math.round(seg / 60)} min`;
  if (seg < 86400) return `hace ${Math.round(seg / 3600)} h`;
  return new Date(fecha).toLocaleDateString("es-PE", { day: "numeric", month: "short" });
}

// Los números suben contando, solo cuando cambian
function contar(el, hasta, formato = (n) => String(Math.round(n))) {
  const desde = Number(el.dataset.valor || 0);
  el.dataset.valor = hasta;
  // Solo se anima cuando el número cambia mientras el docente mira, no al cargar
  if (!el.dataset.listo || desde === hasta || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    el.dataset.listo = "1";
    el.textContent = formato(hasta);
    return;
  }
  const inicio = performance.now();
  const paso = (t) => {
    const p = Math.min(1, (t - inicio) / 700);
    el.textContent = formato(desde + (hasta - desde) * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}

// "Prof. Ramírez" -> "Ramírez"; "Lucía Pérez" -> "Lucía"
function saludo(nombre) {
  const partes = nombre.trim().split(/\s+/).filter((x) => !/^(prof|profe|profa|profesora?|docente|dr|dra|ing|lic|mg|msc)\.?$/i.test(x));
  return partes[0] || nombre.trim();
}

export function initPanelDocente(el, { onNotify, onError }, docente, { alContar, alCambiarCursos }) {
  let datos = null;
  let cursoFiltro = null; // null = todos sus cursos
  let filtro = "todo";
  let busqueda = "";

  el.innerHTML = `
    <header class="encabezado">
      <h1>Hola, ${escapeHtml(saludo(docente.name))}</h1>
      <p>Así van tus cursos. Los datos se actualizan solos cada pocos segundos.</p>
    </header>
    <div class="mis-cursos" id="mis-cursos"></div>
    <div class="resumen" id="resumen">
      <div class="tarjeta-cifra" data-c="alumnos">${icono.alumnos}<b>–</b><span>alumnos en tus cursos</span></div>
      <div class="tarjeta-cifra" data-c="aprobados">${icono.listo}<b>–</b><span>de los ejercicios están aprobados</span></div>
      <div class="tarjeta-cifra" data-c="nota">${icono.corregir}<b>–</b><span>nota promedio de las respuestas</span></div>
      <div class="tarjeta-cifra" data-c="ayuda">${icono.ayuda}<b>–</b><span>ejercicios esperan tu revisión</span></div>
    </div>

    <section class="seccion-docente" data-seccion="ayuda">
      <div class="seccion-titulo">
        <h2>Necesitan tu ayuda</h2>
        <p>Cuando un alumno falla un ejercicio 3 veces, la IA deja de insistir y te lo pasa a ti. Lee su respuesta, déjale un comentario y márcalo como revisado.</p>
      </div>
      <div id="casos" class="casos"></div>
    </section>

    <section class="seccion-docente" data-seccion="alumnos" hidden>
      <div class="seccion-titulo">
        <h2>Tus alumnos</h2>
        <p>Los alumnos de tus cursos, con cuántos ejercicios hicieron y su nota promedio.</p>
      </div>
      <input type="search" id="buscar" class="buscar" placeholder="Buscar por nombre o correo" aria-label="Buscar alumno" />
      <div id="alumnos" class="lista-alumnos"></div>
    </section>

    <section class="seccion-docente" data-seccion="actividad" hidden>
      <div class="seccion-titulo">
        <h2>Qué hizo la IA</h2>
        <p>EduAgent no es una sola IA. Un orquestador reparte el trabajo entre varios agentes. Cada vez que uno trabaja queda anotado aquí, con el modelo que usó y cuánto tardó.</p>
      </div>
      <div class="filtros" role="group" aria-label="Filtrar actividad" id="filtros">
        ${FILTROS.map(([v, t]) => `<button type="button" class="opcion" data-filtro="${v}" aria-pressed="${v === "todo"}">${t}</button>`).join("")}
      </div>
      <p class="velocidad" id="velocidad"></p>
      <ol id="actividad" class="linea-tiempo"></ol>
      <div class="hoja motor-caja">
        <h3>${icono.engranaje}Motor de IA</h3>
        <div class="motor" id="motor"></div>
      </div>
    </section>`;

  const $ = (s) => el.querySelector(s);

  function pintarResumen() {
    const m = datos.metrics;
    const casos = datos.escalated_exercises.length;
    const t = (c) => $(`[data-c="${c}"] b`);
    contar(t("alumnos"), m.total_students ?? 0);
    contar(t("aprobados"), Math.round(m.solve_rate * 100), (n) => `${Math.round(n)} %`);
    if (m.total_attempts) contar(t("nota"), nota20(m.average_score), (n) => `${Math.round(n)}/20`);
    else t("nota").textContent = "Sin notas";
    contar(t("ayuda"), casos);
    $('[data-c="ayuda"]').classList.toggle("alerta", casos > 0);
    alContar(casos);
  }

  function pintarCasos() {
    const casos = datos.escalated_exercises;
    $("#casos").innerHTML = casos.length
      ? casos
          .map(
            (c, i) => `<article class="hoja caso" style="--i:${i}" data-ejercicio="${escapeHtml(c.exercise_id)}">
          <div class="caso-cabeza">
            <span class="avatar" aria-hidden="true">${inicial(c.student_name)}</span>
            <div>
              <h3>${escapeHtml(c.student_name || "Alumno")}</h3>
              <p>${escapeHtml(c.course || "")}${c.course ? ": " : ""}${escapeHtml(c.topic)}</p>
            </div>
            <span class="etiqueta profesor">Usó ${c.attempts_count} intentos y ${c.hints_given} pistas</span>
          </div>
          <details>
            <summary>${icono.flecha}Ver el ejercicio y lo que respondió</summary>
            <div class="caso-detalle">
              <div><h4>El ejercicio</h4><p>${escapeHtml(c.statement || "")}</p></div>
              <div><h4>Su última respuesta${c.last_score != null ? ` (nota ${nota20(c.last_score)}/20)` : ""}</h4><p class="respuesta-alumno">${escapeHtml(c.last_answer || "Sin respuesta")}</p></div>
              ${c.last_diagnosis ? `<div><h4>Lo que vio la IA</h4><p>${escapeHtml(c.last_diagnosis)}</p></div>` : ""}
            </div>
          </details>
          <form class="caso-form">
            <label for="nota-${i}">Tu comentario para ${escapeHtml((c.student_name || "el alumno").split(" ")[0])}</label>
            <textarea id="nota-${i}" name="nota" rows="2" required minlength="5" maxlength="2000" placeholder="Por ejemplo: revisemos juntos cómo plantear la restricción en la próxima clase."></textarea>
            <button type="submit" class="btn btn-tinta">${icono.listo}Marcar como revisado</button>
          </form>
        </article>`
          )
          .join("")
      : `<div class="hoja vacio feliz">${icono.listo}<h3>Todo en orden</h3><p>Nadie necesita tu ayuda por ahora. Cuando un alumno falle un ejercicio 3 veces, aparecerá aquí.</p></div>`;
  }

  function pintarAlumnos() {
    const q = busqueda.trim().toLowerCase();
    const lista = datos.students.filter((a) => !q || a.name.toLowerCase().includes(q) || a.email.toLowerCase().includes(q));
    $("#alumnos").innerHTML = lista.length
      ? lista
          .map((a, i) => {
            const [estado, clase] = a.escalated
              ? ["Necesita ayuda", "profesor"]
              : a.exercises
                ? ["Al día", "resuelto"]
                : ["Aún sin ejercicios", ""];
            return `<div class="hoja alumno" style="--i:${Math.min(i, 12)}">
              <span class="avatar" aria-hidden="true">${inicial(a.name)}</span>
              <div class="alumno-datos"><strong>${escapeHtml(a.name)}</strong><span>${escapeHtml(a.email)}</span>
                <div class="chips">${a.courses.map((c) => `<span class="chip">${escapeHtml(c)}</span>`).join("")}</div>
              </div>
              <dl class="alumno-cifras">
                <div><dt>Ejercicios</dt><dd>${a.exercises}</dd></div>
                <div><dt>Aprobados</dt><dd>${a.solved}</dd></div>
                <div><dt>Nota promedio</dt><dd>${a.average_score != null ? `${nota20(a.average_score)}/20` : "–"}</dd></div>
              </dl>
              <span class="etiqueta ${clase}">${estado}</span>
            </div>`;
          })
          .join("")
      : `<p class="vacio">${q ? "Ningún alumno coincide con la búsqueda." : "Todavía no hay alumnos en tus cursos. Aparecerán cuando se registren eligiendo tu curso."}</p>`;
  }

  function pintarActividad() {
    const lat = datos.metrics.average_latency_ms;
    $("#velocidad").innerHTML = lat ? `${icono.actividad}<span>La IA responde en <b>${(lat / 1000).toFixed(1)} segundos</b> en promedio.</span>` : "";
    const trazas = datos.traces.filter((t) => {
      const a = ACCIONES[t.agent];
      if (filtro === "todo") return true;
      if (filtro === "seguridad") return t.status === "REJECTED_GUARD" || t.agent === "input_guard";
      return a?.tipo === filtro;
    });
    $("#actividad").innerHTML = trazas.length
      ? trazas
          .slice(0, 80)
          .map((t, i) => {
            const a = ACCIONES[t.agent] || { texto: "trabajó", icono: "actividad" };
            const [res, clase] = RESULTADO[t.status] || [t.status, ""];
            const quien = t.student_name ? `<b>${escapeHtml(t.student_name)}</b>${t.course ? ` en ${escapeHtml(t.course)}` : ""}: ` : "";
            return `<li class="evento ${clase}" style="--i:${Math.min(i, 12)}">
              <span class="evento-icono">${icono[a.icono] || icono.actividad}</span>
              <div>
                <p>${quien}el <b>${AGENTE[t.agent] || escapeHtml(t.agent)}</b> ${a.texto}.</p>
                <small>${haceCuanto(t.timestamp)}${t.model_used ? `, con ${escapeHtml(t.model_used)}` : ""}, en ${(t.latency_ms / 1000).toFixed(1)} s</small>
              </div>
              <span class="resultado ${clase}">${res}</span>
            </li>`;
          })
          .join("")
      : `<li class="vacio">No hay actividad de este tipo todavía.</li>`;
  }

  function pintarCursos() {
    const cursos = docente.courses || [];
    const caja = $("#mis-cursos");
    if (!cursos.length) {
      caja.innerHTML = `<div class="aviso-cursos">${icono.alumnos}<p><b>Agrega los cursos que enseñas</b> para ver solo a tus alumnos. Por ahora ves a todos.</p>
        <button type="button" class="btn btn-tinta" data-editar-cursos>Agregar mis cursos</button></div>`;
      return;
    }
    caja.innerHTML = `
      <div class="filtro-cursos con-marcador" role="group" aria-label="Ver curso">
        <span class="marcador" aria-hidden="true"></span>
        <button type="button" data-curso="" aria-pressed="${!cursoFiltro}">Todos mis cursos</button>
        ${cursos.map((c) => `<button type="button" data-curso="${escapeHtml(c)}" aria-pressed="${cursoFiltro === c}">${escapeHtml(c)}</button>`).join("")}
      </div>
      <button type="button" class="btn btn-texto" data-editar-cursos>${icono.engranaje}Editar cursos</button>`;
    requestAnimationFrame(() => moverMarca());
  }

  function moverMarca() {
    const grupo = $(".filtro-cursos");
    const marca = grupo?.querySelector(".marcador");
    const b = grupo?.querySelector('[aria-pressed="true"]');
    if (!marca || !b) return;
    marca.style.width = `${b.offsetWidth}px`;
    marca.style.height = `${b.offsetHeight}px`;
    marca.style.transform = `translate(${b.offsetLeft}px, ${b.offsetTop}px)`;
    marca.classList.add("visible");
  }

  async function editarCursos() {
    const dialogo = document.createElement("dialog");
    dialogo.className = "hoja dialogo";
    dialogo.setAttribute("aria-labelledby", "titulo-cursos");
    dialogo.innerHTML = `
      <div class="dialogo-cabeza">
        <div><h2 id="titulo-cursos">Tus cursos</h2><p>Solo verás a los alumnos que estudian estos cursos.</p></div>
        <button type="button" class="btn btn-texto cerrar" data-cerrar aria-label="Cerrar">×</button>
      </div>
      <div id="editor-cursos"></div>
      <div class="botones"><button type="button" class="btn btn-tinta" data-guardar>Guardar cursos</button></div>`;
    document.body.append(dialogo);
    const editor = selectorCursos(dialogo.querySelector("#editor-cursos"), { iniciales: docente.courses || [], id: "editar-curso" });
    getCatalog().then((r) => editor.setCatalogo(r.courses || [])).catch(() => {});
    const cerrar = () => {
      dialogo.classList.add("cerrando");
      setTimeout(() => dialogo.remove(), 160);
    };
    dialogo.addEventListener("close", () => dialogo.remove());
    dialogo.querySelector("[data-cerrar]").addEventListener("click", cerrar);
    dialogo.addEventListener("click", (e) => e.target === dialogo && cerrar());
    dialogo.querySelector("[data-guardar]").addEventListener("click", async (e) => {
      const boton = e.currentTarget;
      if (editor.pendiente()) await editor.agregarPendiente();
      const cursos = editor.valores();
      if (!cursos.length) {
        onNotify("error", "Agrega al menos un curso.");
        return editor.enfocar();
      }
      boton.disabled = true;
      try {
        const perfil = await updateTeacherCourses(cursos);
        docente.courses = perfil.courses;
        alCambiarCursos?.(perfil.courses);
        if (cursoFiltro && !perfil.courses.includes(cursoFiltro)) cursoFiltro = null;
        pintarCursos();
        datos = null;
        cargar();
        onNotify("success", "Cursos guardados.");
        cerrar();
      } catch (err) {
        onError(err);
        boton.disabled = false;
      }
    });
    dialogo.showModal();
    editor.enfocar();
  }

  $("#mis-cursos").addEventListener("click", (e) => {
    if (e.target.closest("[data-editar-cursos]")) return editarCursos();
    const b = e.target.closest("[data-curso]");
    if (!b || b.getAttribute("aria-pressed") === "true") return;
    cursoFiltro = b.dataset.curso || null;
    el.querySelectorAll("[data-curso]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    moverMarca();
    datos = null;
    cargar();
  });
  window.addEventListener("resize", moverMarca);

  async function cargar() {
    try {
      const pedido = cursoFiltro;
      const nuevos = await getAudit(pedido ? { course: pedido } : {});
      if (pedido !== cursoFiltro) return; // Cambió de curso mientras cargaba
      const cambiaron = JSON.stringify(nuevos) !== JSON.stringify(datos);
      datos = nuevos;
      pintarResumen();
      if (cambiaron) {
        // No se repintan los casos mientras el docente escribe su comentario
        if (!el.querySelector(".caso textarea:focus") && !el.querySelector(".caso textarea:not(:placeholder-shown)")) pintarCasos();
        pintarAlumnos();
        pintarActividad();
      }
    } catch (err) {
      onError(err);
    }
  }

  async function cargarMotor() {
    try {
      const h = await checkHealth();
      const g = h.providers?.gemini || {};
      const q = h.providers?.groq || {};
      $("#motor").innerHTML = `
        <span><i class="punto ${g.configured ? "" : "apagado"}"></i>Gemini ${g.configured ? `(${escapeHtml(h.primary_model)})` : "sin clave"}</span>
        <span><i class="punto ${q.configured ? "" : "apagado"}"></i>Groq ${q.configured ? `(${escapeHtml(q.primary_model || "")})` : "sin clave"}</span>
        <label>Usar
          <select id="proveedor">
            <option value="auto">Automático: Gemini y, si falla, Groq</option>
            <option value="gemini" ${g.configured ? "" : "disabled"}>Solo Gemini</option>
            <option value="groq" ${q.configured ? "" : "disabled"}>Solo Groq</option>
          </select>
        </label>`;
      $("#proveedor").value = h.selected_provider || "auto";
      $("#proveedor").addEventListener("change", async (e) => {
        try {
          await selectProvider(e.target.value);
          onNotify("success", "Motor de IA actualizado.");
        } catch (err) {
          onError(err);
          cargarMotor();
        }
      });
    } catch {
      $("#motor").textContent = "No se pudo consultar el estado del motor de IA.";
    }
  }

  $("#casos").addEventListener("submit", async (e) => {
    e.preventDefault();
    const tarjeta = e.target.closest(".caso");
    const comentario = tarjeta.querySelector('[name="nota"]');
    if (!comentario.checkValidity()) return comentario.reportValidity();
    const boton = tarjeta.querySelector('button[type="submit"]');
    boton.disabled = true;
    try {
      await resolveEscalation(tarjeta.dataset.ejercicio, {
        teacher_id: docente.teacher_id,
        teacher_note: comentario.value.trim(),
      });
      tarjeta.classList.add("resuelto-salir");
      onNotify("success", "Ejercicio marcado como revisado. El alumno ya puede ver tu comentario.");
      setTimeout(() => {
        tarjeta.remove();
        datos = null;
        cargar();
      }, 380);
    } catch (err) {
      onError(err);
      boton.disabled = false;
    }
  });
  $("#buscar").addEventListener("input", (e) => {
    busqueda = e.target.value;
    if (datos) pintarAlumnos();
  });
  $("#filtros").addEventListener("click", (e) => {
    const b = e.target.closest("[data-filtro]");
    if (!b) return;
    filtro = b.dataset.filtro;
    el.querySelectorAll("[data-filtro]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    if (datos) pintarActividad();
  });

  pintarCursos();
  cargar();
  cargarMotor();
  // Los cursos guardados en este navegador pueden estar desactualizados
  getTeacherMe()
    .then((perfil) => {
      if (JSON.stringify(perfil.courses) === JSON.stringify(docente.courses || [])) return;
      docente.courses = perfil.courses;
      alCambiarCursos?.(perfil.courses);
      pintarCursos();
    })
    .catch(() => {});
  const reloj = setInterval(() => document.visibilityState === "visible" && cargar(), 15000);

  return {
    mostrarSeccion(seccion) {
      el.querySelectorAll(".seccion-docente").forEach((s) => {
        const visible = s.dataset.seccion === seccion;
        if (visible && s.hidden) {
          s.hidden = false;
          s.classList.remove("aparecer");
          void s.offsetWidth; // Reinicia la animación de entrada
          s.classList.add("aparecer");
        } else if (!visible) s.hidden = true;
      });
      if (datos) cargar();
    },
    destruir: () => {
      clearInterval(reloj);
      window.removeEventListener("resize", moverMarca);
    },
  };
}
