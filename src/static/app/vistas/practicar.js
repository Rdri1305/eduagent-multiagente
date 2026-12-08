import { createExercise, requestHint, submitAttempt } from "../apiClient.js";
import { icono } from "../iconos.js";
import { interpretar } from "../interpretar.js";
import { formatInline, formatMarkdown } from "../markdown.js";
import { toJpeg } from "../screenShare.js";
import { escapeHtml, getState, setState, subscribe } from "../state.js";

const ESTADOS = {
  ACTIVE: ["En curso", ""],
  SOLVED: ["Resuelto", "resuelto"],
  ESCALATED: ["Con tu profesor", "profesor"],
  REVIEWED_BY_TEACHER: ["Revisado por tu profesor", "resuelto"],
};
const NIVELES = { basico: "Básico", intermedio: "Intermedio", avanzado: "Avanzado" };
const NIVEL_PISTA = { 1: "Pista 1: el concepto", 2: "Pista 2: dónde está el error", 3: "Pista 3: cómo plantearlo" };

// Foto de la hoja: se reduce y se pasa a JPEG antes de enviarla (con más detalle que una
// captura de pantalla, para que se lea la letra a mano).
async function leerFoto(archivo) {
  const bitmap = await createImageBitmap(archivo);
  return toJpeg(bitmap, bitmap.width, bitmap.height, 1_600_000);
}

// La nota se muestra sobre 20, como en el colegio y la universidad.
// Cuando la nota es nueva, el círculo se dibuja y el número sube contando.
function nota(score, aprobada, animar) {
  const vigesimal = Math.round(score / 5);
  return `<div class="nota ${aprobada ? "aprobada" : "desaprobada"}${animar ? " animar" : ""}" role="img" aria-label="Nota ${vigesimal} de 20">
    <svg viewBox="0 0 112 112" aria-hidden="true">
      <path pathLength="1" d="M58 8c27 1 47 22 46 48-1 27-23 48-50 47C28 102 8 81 9 55 10 30 30 9 56 9c5 0 9 1 12 3"
        fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/>
    </svg>
    <div><span class="valor" data-hasta="${vigesimal}">${animar ? 0 : vigesimal}</span><small>de 20</small></div>
  </div>`;
}

function contarNota(el) {
  const valor = el.querySelector(".nota.animar .valor");
  if (!valor) return;
  const hasta = Number(valor.dataset.hasta);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    valor.textContent = hasta;
    return;
  }
  const inicio = performance.now() + 250;
  const paso = (t) => {
    const p = Math.max(0, Math.min(1, (t - inicio) / 900));
    valor.textContent = Math.round(hasta * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}

function criterio(nombre, valor, max) {
  const pct = Math.max(0, Math.min(100, (valor / max) * 100));
  return `<div class="criterio"><span>${nombre}</span><div class="barra"><span style="width:${pct.toFixed(0)}%"></span></div><b>${valor}/${max}</b></div>`;
}

export function initPracticar(el, { onNotify, onError }) {
  let nivel = "";
  let borrador = "";
  let foto = null;
  let idActual = null;
  let notaAnimada = null; // El intento cuya nota ya se animó
  let pistaAnimada = null;
  let ocupado = "";

  el.innerHTML = `
    <header class="encabezado">
      <h1>Practicar</h1>
      <p>Pide un ejercicio del tema que quieras. Tienes 3 intentos y 3 pistas; si no sale, tu profesor lo revisa contigo.</p>
    </header>
    <div class="practica">
      <div class="lado-practica">
      <form class="hoja panel-nuevo" id="form-nuevo">
        <h2>Nuevo ejercicio</h2>
        <div class="campo">
          <label for="tema">Tema</label>
          <input id="tema" type="text" required minlength="2" maxlength="100" placeholder="Por ejemplo: ecuaciones de segundo grado" />
        </div>
        <div class="eleccion" id="eleccion-tema" hidden></div>
        <div class="campo">
          <label id="dif-etiqueta">Dificultad</label>
          <div class="opciones" role="group" aria-labelledby="dif-etiqueta" id="dificultad">
            <button type="button" class="opcion" data-nivel="" aria-pressed="true">Según mi avance</button>
            <button type="button" class="opcion" data-nivel="basico" aria-pressed="false">Básico</button>
            <button type="button" class="opcion" data-nivel="intermedio" aria-pressed="false">Intermedio</button>
            <button type="button" class="opcion" data-nivel="avanzado" aria-pressed="false">Avanzado</button>
          </div>
        </div>
        <button class="btn btn-tinta" type="submit" id="btn-crear">Crear ejercicio</button>
      </form>
      <section class="hoja historial" id="historial" hidden aria-labelledby="titulo-historial">
        <h2 id="titulo-historial">Tus ejercicios</h2>
        <ol id="lista-ejercicios"></ol>
      </section>
      </div>
      <div id="area"></div>
    </div>`;

  const $ = (s) => el.querySelector(s);

  // Ejercicios anteriores de esta materia: se puede volver a cualquiera
  function pintarHistorial() {
    const { exercises = [], activeExercise } = getState();
    $("#historial").hidden = exercises.length === 0;
    $("#lista-ejercicios").innerHTML = [...exercises]
      .reverse()
      .map((e) => {
        const [estado, clase] = ESTADOS[e.status] || [e.status, ""];
        const actual = e.exercise_id === activeExercise?.exercise_id;
        return `<li><button type="button" data-ejercicio="${escapeHtml(e.exercise_id)}" ${actual ? 'aria-current="true"' : ""}>
          <span>${escapeHtml(e.topic)}</span><span class="etiqueta ${clase}">${estado}</span></button></li>`;
      })
      .join("");
  }

  function pintar() {
    pintarHistorial();
    const { activeExercise: ej, lastAttempt: intento, lastHint: pista } = getState();
    const area = $("#area");
    if (!ej) {
      area.innerHTML = `<div class="hoja vacio">
        <h2>Todavía no hay ejercicio</h2>
        <p>Escribe un tema a la izquierda, o pídeselo a tu tutor en Estudiar.</p>
      </div>`;
      return;
    }
    if (ej.exercise_id !== idActual) {
      idActual = ej.exercise_id;
      borrador = "";
      foto = null;
    }
    const [estado, claseEstado] = ESTADOS[ej.status] || [ej.status, ""];
    const activo = ej.status === "ACTIVE";
    const ev = intento?.evaluation;
    const ejemplos = (ej.sample_cases || [])
      .map((c) => `<tr><td><code>${escapeHtml(c.in)}</code></td><td><code>${escapeHtml(c.out)}</code></td></tr>`)
      .join("");

    area.innerHTML = `<article class="hoja ejercicio">
      <div class="ejercicio-cabeza">
        <h2>${escapeHtml(ej.topic)}</h2>
        <div class="etiquetas">
          <span class="etiqueta">${NIVELES[ej.difficulty] || ej.difficulty}</span>
          <span class="etiqueta ${claseEstado}">${estado}</span>
        </div>
      </div>
      <div class="contadores">
        <span>Intentos <b>${ej.attempts_count} de 3</b></span>
        <span>Pistas <b>${ej.hints_given} de 3</b></span>
      </div>
      <div class="enunciado">${formatMarkdown(ej.statement)}</div>
      ${ej.constraints?.length ? `<div><h3>Ten en cuenta</h3><ul class="condiciones">${ej.constraints.map((c) => `<li>${formatInline(c)}</li>`).join("")}</ul></div>` : ""}
      ${ejemplos ? `<div><h3>Ejemplos</h3><table><thead><tr><th>Entrada</th><th>Salida esperada</th></tr></thead><tbody>${ejemplos}</tbody></table></div>` : ""}
      ${ej.teacher_note ? `<div class="comentario-profesor">${icono.docente}<div><b>Comentario de tu profesor</b><p>${formatInline(ej.teacher_note)}</p></div></div>` : ""}
      <div class="zona-respuesta" ${activo ? "" : "hidden"}>
      <div class="campo">
        <label for="respuesta">Tu respuesta</label>
        <textarea id="respuesta" class="respuesta" maxlength="8000" placeholder="Escribe tu respuesta y cómo llegaste a ella. Si lo resolviste en tu cuaderno, sube una foto de tu hoja." ${activo ? "" : "disabled"}>${escapeHtml(borrador)}</textarea>
        ${foto ? `<div class="adjunto">
          <img src="${foto}" alt="Foto de tu hoja" />
          <span>${ocupado === "intento" ? "Leyendo tu hoja..." : "Se enviará con tu respuesta"}</span>
          ${ocupado ? "" : `<button type="button" class="btn btn-texto" id="quitar-foto">Quitar</button>`}
        </div>` : ""}
      </div>
      <div class="botones">
        <button type="button" class="btn btn-tinta" id="btn-intento" ${activo && !ocupado ? "" : "disabled"}>${ocupado === "intento" ? "Revisando tu respuesta..." : "Enviar respuesta"}</button>
        ${activo ? `<button type="button" class="btn btn-borde" id="btn-foto" ${ocupado ? "disabled" : ""}>${icono.imagen}${foto ? "Cambiar foto" : "Subir foto de tu hoja"}</button>
        <input type="file" id="archivo-foto" accept="image/*" hidden />` : ""}
        <button type="button" class="btn btn-resaltar" id="btn-pedir-pista" ${activo && !ocupado && ej.hints_given < 3 ? "" : "disabled"}>${icono.pista}${ocupado === "pista" ? "Pensando una pista..." : "Pedir pista"}</button>
      </div>
      </div>
      ${ev || pista || ej.status === "ESCALATED" ? `<div class="correccion${ev && notaAnimada !== intento ? " animar" : ""}">
        ${ev ? `${nota(ev.score, ev.is_correct, notaAnimada !== intento)}
        <div class="veredicto">
          <h3>${ev.is_correct ? "Ejercicio aprobado" : "Todavía no, pero vas por buen camino"}</h3>
          <div class="rubrica">
            ${criterio("Exactitud", ev.rubric.accuracy, 50)}
            ${criterio("Razonamiento", ev.rubric.reasoning, 30)}
            ${criterio("Claridad", ev.rubric.clarity, 20)}
          </div>
        </div>
        <div class="diagnostico">
          <p>${formatInline(ev.diagnostics.summary)}</p>
          ${ev.diagnostics.failed_edge_cases?.length ? `<div><h3>Revisa esto</h3><ul>${ev.diagnostics.failed_edge_cases.map((f) => `<li>${formatInline(f)}</li>`).join("")}</ul></div>` : ""}
        </div>` : ""}
        ${pista ? `<div class="pista${pistaAnimada !== pista ? " entra" : ""}">
          <span class="nivel">${NIVEL_PISTA[pista.hint_level] || `Pista ${pista.hint_level}`}</span>
          <p class="pregunta">${formatInline(pista.socratic_question)}</p>
          <p>${formatInline(pista.pedagogical_tip)}</p>
          ${pista.recommended_readings?.length ? `<p><b>Para repasar:</b> ${pista.recommended_readings.map(escapeHtml).join("; ")}</p>` : ""}
        </div>` : ""}
        ${ej.status === "ESCALATED" ? `<div class="aviso-profesor" style="grid-column:1/-1">Usaste los 3 intentos. Tu profesor ya puede ver este ejercicio para revisarlo contigo.</div>` : ""}
      </div>` : ""}
    </article>`;

    if (ev && notaAnimada !== intento) {
      contarNota(area);
      notaAnimada = intento;
    }
    pistaAnimada = pista;
    const resp = $("#respuesta");
    resp?.addEventListener("input", () => (borrador = resp.value));
    resp?.addEventListener("paste", (e) => {
      const archivo = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
      if (!archivo) return;
      e.preventDefault();
      ponerFoto(archivo);
    });
    $("#btn-foto")?.addEventListener("click", () => $("#archivo-foto").click());
    $("#archivo-foto")?.addEventListener("change", (e) => {
      const archivo = e.target.files[0];
      if (archivo) ponerFoto(archivo);
    });
    $("#quitar-foto")?.addEventListener("click", () => {
      foto = null;
      pintar();
    });
    $("#btn-intento")?.addEventListener("click", enviar);
    $("#btn-pedir-pista")?.addEventListener("click", pedirPista);
  }

  async function ponerFoto(archivo) {
    try {
      foto = await leerFoto(archivo);
      pintar();
    } catch {
      onNotify("error", "No se pudo abrir esa imagen. Prueba con una foto en JPG o PNG.");
    }
  }

  async function enviar() {
    const ej = getState().activeExercise;
    const texto = borrador.trim();
    if (!texto && !foto) {
      onNotify("warning", "Escribe tu respuesta o sube una foto de tu hoja.");
      $("#respuesta")?.focus();
      return;
    }
    ocupado = "intento";
    pintar();
    try {
      const r = await submitAttempt(ej.exercise_id, { source_code: texto, image: foto || undefined });
      foto = null;
      const s = getState().session;
      setState({
        session: s ? { ...s, current_difficulty: r.next_recommended_difficulty } : s,
        activeExercise: {
          ...ej,
          attempts_count: r.attempt_number,
          hints_given: r.feedback ? Math.max(ej.hints_given, r.feedback.hint_level) : ej.hints_given,
          status: r.exercise_status,
        },
        lastAttempt: r,
        lastHint: r.feedback || null,
      });
      if (r.evaluation.is_correct) onNotify("success", `Aprobado con ${Math.round(r.evaluation.score / 5)} de 20.`);
    } catch (err) {
      onError(err);
    } finally {
      ocupado = "";
      pintar();
    }
  }

  async function pedirPista() {
    const ej = getState().activeExercise;
    ocupado = "pista";
    pintar();
    try {
      const r = await requestHint(ej.exercise_id);
      setState({ activeExercise: { ...ej, hints_given: r.hints_given }, lastHint: r.feedback });
    } catch (err) {
      onError(err);
    } finally {
      ocupado = "";
      pintar();
    }
  }

  $("#dificultad").addEventListener("click", (e) => {
    const b = e.target.closest("[data-nivel]");
    if (!b) return;
    nivel = b.dataset.nivel;
    el.querySelectorAll("[data-nivel]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
  $("#form-nuevo").addEventListener("submit", async (e) => {
    e.preventDefault();
    const tema = $("#tema");
    if (!tema.checkValidity()) return tema.reportValidity();
    const boton = $("#btn-crear");
    boton.disabled = true;
    boton.textContent = "Revisando el tema...";
    try {
      const elegido = await interpretar(tema.value.trim(), {
        tipo: "tema",
        materia: getState().session.course,
        caja: $("#eleccion-tema"),
      });
      tema.value = elegido.valor;
      boton.textContent = "Preparando tu ejercicio...";
      const payload = { topic: elegido.valor };
      if (nivel) payload.difficulty = nivel;
      const ej = await createExercise(getState().session.session_id, payload);
      setState({ activeExercise: ej, lastAttempt: null, lastHint: null });
    } catch (err) {
      onError(err);
    } finally {
      boton.disabled = false;
      boton.textContent = "Crear ejercicio";
    }
  });

  $("#lista-ejercicios").addEventListener("click", (e) => {
    const b = e.target.closest("[data-ejercicio]");
    if (!b || ocupado) return;
    const elegido = getState().exercises.find((x) => x.exercise_id === b.dataset.ejercicio);
    if (elegido && elegido.exercise_id !== getState().activeExercise?.exercise_id) {
      setState({ activeExercise: elegido, lastAttempt: null, lastHint: null });
    }
  });

  const dejar = subscribe((s, prev) => {
    // El ejercicio activo también se actualiza en la lista
    if (s.activeExercise && s.activeExercise !== prev.activeExercise) {
      const lista = s.exercises || [];
      const i = lista.findIndex((x) => x.exercise_id === s.activeExercise.exercise_id);
      const nueva = i >= 0 ? lista.map((x, j) => (j === i ? s.activeExercise : x)) : [...lista, s.activeExercise];
      setState({ exercises: nueva });
      if (!ocupado) pintar();
      return;
    }
    if (s.activeExercise !== prev.activeExercise || s.lastAttempt !== prev.lastAttempt || s.lastHint !== prev.lastHint) {
      if (!ocupado) pintar();
    } else if (s.exercises !== prev.exercises) {
      pintarHistorial();
    }
  });
  pintar();
  return { destruir: dejar };
}
