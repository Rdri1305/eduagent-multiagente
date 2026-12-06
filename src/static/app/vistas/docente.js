import { checkHealth, getAudit, resolveEscalation, selectProvider } from "../apiClient.js";
import { escapeHtml } from "../state.js";

// El sistema aún no tiene inicio de sesión para docentes: se usa un identificador fijo.
const DOCENTE_ID = "00000000-0000-0000-0000-000000000001";
const RESULTADOS = {
  SUCCESS: "Bien",
  FALLBACK_MODEL: "Bien, con modelo de respaldo",
  RETRY_FORMAT: "Bien, tras corregir el formato",
  REJECTED_GUARD: "Bloqueado por seguridad",
  ERROR_TIMEOUT: "Sin respuesta a tiempo",
  ERROR_429: "Límite de uso alcanzado",
  ERROR_SCHEMA: "Respuesta inválida de la IA",
};
const AGENTES = { generador: "Generador", verificador: "Verificador", tutor: "Tutor", asistente: "Asistente", orquestador: "Orquestador" };

export function initDocente(el, { onNotify, onError }) {
  let estado = "";
  let datos = null;

  el.innerHTML = `
    <header class="encabezado">
      <h1>Panel del docente</h1>
      <p>Avance de tus estudiantes, ejercicios que necesitan tu revisión y el registro de cada paso del sistema.</p>
    </header>
    <div class="docente">
      <div class="hoja cifras" id="cifras"></div>
      <section class="hoja seccion">
        <div class="seccion-cabeza">
          <h2>Para revisar</h2>
          <button type="button" class="btn btn-borde" id="actualizar">Actualizar</button>
        </div>
        <div id="casos"></div>
      </section>
      <section class="hoja seccion">
        <div class="seccion-cabeza">
          <h2>Registro de actividad</h2>
          <select id="filtro" aria-label="Filtrar por estado del ejercicio" style="width:auto">
            <option value="">Todos los ejercicios</option>
            <option value="ACTIVE">En curso</option>
            <option value="SOLVED">Resueltos</option>
            <option value="ESCALATED">Con el profesor</option>
            <option value="REVIEWED_BY_TEACHER">Revisados</option>
          </select>
        </div>
        <div class="tabla-scroll" id="trazas"></div>
      </section>
      <section class="hoja seccion">
        <h2>Motor de IA</h2>
        <div class="motor" id="motor"></div>
      </section>
    </div>`;

  const $ = (s) => el.querySelector(s);

  function pintar() {
    const m = datos?.metrics;
    $("#cifras").innerHTML = [
      [m?.total_sessions ?? "–", "sesiones"],
      [m?.total_attempts ?? "–", "respuestas enviadas"],
      [m ? `${Math.round(m.solve_rate * 100)} %` : "–", "ejercicios resueltos"],
      [m ? `${Math.round(m.average_score / 5)}/20` : "–", "nota promedio"],
      [m ? `${(m.average_latency_ms / 1000).toFixed(1)} s` : "–", "tiempo de respuesta"],
    ].map(([v, l]) => `<div class="cifra"><b>${v}</b><span>${l}</span></div>`).join("");

    const casos = datos?.escalated_exercises || [];
    $("#casos").innerHTML = casos.length
      ? casos.map((c) => `<div class="caso">
          <div><h3>${escapeHtml(c.topic)}</h3><p>Usó ${c.attempts_count} de 3 intentos y ${c.hints_given} de 3 pistas.</p></div>
          <form data-ejercicio="${escapeHtml(c.exercise_id)}">
            <input type="text" name="nota" required minlength="5" maxlength="2000" placeholder="Tu comentario para el estudiante" aria-label="Comentario para el estudiante" />
            <button type="submit" class="btn btn-tinta">Marcar como revisado</button>
          </form>
        </div>`).join("")
      : `<p class="vacio" style="padding:1rem">No hay ejercicios pendientes. Cuando un estudiante use sus 3 intentos sin aprobar, aparecerá aquí.</p>`;

    const trazas = datos?.traces || [];
    $("#trazas").innerHTML = trazas.length
      ? `<table><thead><tr><th>Agente</th><th>Modelo</th><th>Tiempo</th><th>Resultado</th><th>Hora</th></tr></thead><tbody>${trazas
          .map((t) => `<tr><td>${AGENTES[t.agent] || escapeHtml(t.agent)}</td><td>${escapeHtml(t.model_used || "—")}</td><td>${(t.latency_ms / 1000).toFixed(1)} s</td><td>${RESULTADOS[t.status] || escapeHtml(t.status)}</td><td>${new Date(t.timestamp).toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit" })}</td></tr>`)
          .join("")}</tbody></table>`
      : `<p class="vacio" style="padding:1rem">Aún no hay actividad registrada.</p>`;
  }

  async function cargar(aviso = false) {
    try {
      datos = await getAudit({ status: estado || undefined });
      pintar();
      if (aviso) onNotify("success", "Panel actualizado.");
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
    } catch (err) {
      $("#motor").textContent = "No se pudo consultar el estado del motor de IA.";
    }
  }

  $("#actualizar").addEventListener("click", () => cargar(true));
  $("#filtro").addEventListener("change", (e) => {
    estado = e.target.value;
    cargar();
  });
  $("#casos").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target.closest("form");
    const comentario = form.querySelector('[name="nota"]');
    if (!comentario.checkValidity()) return comentario.reportValidity();
    form.querySelector("button").disabled = true;
    try {
      await resolveEscalation(form.dataset.ejercicio, { teacher_id: DOCENTE_ID, teacher_note: comentario.value.trim() });
      await cargar();
      onNotify("success", "Ejercicio marcado como revisado.");
    } catch (err) {
      onError(err);
      form.querySelector("button").disabled = false;
    }
  });

  pintar();
  return {
    mostrar: () => {
      cargar();
      cargarMotor();
    },
  };
}
