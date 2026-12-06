import { getAudit, resolveEscalation } from "../apiClient.js";
import { escapeHtml, getState, setState, subscribe } from "../state.js";

export function initTeacherPanel(container, { onNotify, onError }) {
  if (!container) return;

  let filterSessionId = "";
  let filterStatus = "";

  async function fetchAudit() {
    try {
      const data = await getAudit({
        session_id: filterSessionId.trim() || undefined,
        status: filterStatus || undefined,
      });
      setState({ auditData: data });
      onNotify("success", "Panel docente actualizado.");
    } catch (err) {
      onError(err);
    }
  }

  function render() {
    const { auditData } = getState();
    const metrics = auditData?.metrics;
    const escalated = auditData?.escalated_exercises || [];
    const traces = auditData?.traces || [];

    const escalatedHtml = escalated.length
      ? escalated
          .map(
            (ex) => `
        <div class="meta-box" style="margin-bottom:0.85rem;">
          <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.5rem;">
            <strong>${escapeHtml(ex.exercise_id)} · ${escapeHtml(ex.topic)}</strong>
            <span class="badge badge-${escapeHtml(ex.status)}">${escapeHtml(ex.status)}</span>
          </div>
          <p class="muted" style="margin-bottom:0.6rem;">
            Sesión: ${escapeHtml(ex.session_id)} | Intentos: ${ex.attempts_count}/3 | Pistas: ${
              ex.hints_given
            }/3
          </p>
          ${
            ex.status === "ESCALATED"
              ? `
            <form class="resolve-form" data-exercise-id="${escapeHtml(ex.exercise_id)}">
              <div class="filter-bar">
                <div class="form-group">
                  <label>UUID del Docente</label>
                  <input type="text" name="teacher_id" required placeholder="00000000-0000-0000-0000-000000000001" />
                </div>
                <div class="form-group" style="flex:2;">
                  <label>Nota / Retroalimentación del Docente</label>
                  <input type="text" name="teacher_note" required minlength="5" maxlength="2000" placeholder="Explicación aprobada para el estudiante..." />
                </div>
                <button type="submit" class="btn btn-primary">Resolver Caso</button>
              </div>
            </form>
          `
              : ""
          }
        </div>
      `
          )
          .join("")
      : `<p class="muted">No hay ejercicios escalados para los filtros seleccionados.</p>`;

    const tracesHtml = traces.length
      ? traces
          .map(
            (t) => `
        <tr>
          <td><code>${escapeHtml(t.step_id)}</code></td>
          <td>${escapeHtml(t.agent)}</td>
          <td>${escapeHtml(t.model_used || "-")}</td>
          <td>${escapeHtml(t.latency_ms)} ms</td>
          <td>${escapeHtml(t.status)}</td>
          <td>${escapeHtml(t.timestamp)}</td>
        </tr>
      `
          )
          .join("")
      : `<tr><td colspan="6" class="muted">Sin trazas registradas.</td></tr>`;

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Panel Docente — Métricas y Supervisión (CU-04 / CU-05)</h2>
          <button id="btn-refresh-audit" type="button" class="btn btn-primary">Actualizar Panel</button>
        </div>

        <div class="filter-bar">
          <div class="form-group">
            <label for="audit-session-filter">Filtrar por Session ID (UUID)</label>
            <input id="audit-session-filter" type="text" value="${escapeHtml(
              filterSessionId
            )}" placeholder="Opcional..." />
          </div>
          <div class="form-group">
            <label for="audit-status-filter">Estado de ejercicio</label>
            <select id="audit-status-filter">
              <option value="" ${filterStatus === "" ? "selected" : ""}>Todos</option>
              <option value="ACTIVE" ${filterStatus === "ACTIVE" ? "selected" : ""}>ACTIVE</option>
              <option value="SOLVED" ${filterStatus === "SOLVED" ? "selected" : ""}>SOLVED</option>
              <option value="ESCALATED" ${filterStatus === "ESCALATED" ? "selected" : ""}>ESCALATED</option>
              <option value="REVIEWED_BY_TEACHER" ${
                filterStatus === "REVIEWED_BY_TEACHER" ? "selected" : ""
              }>REVIEWED_BY_TEACHER</option>
            </select>
          </div>
        </div>

        ${
          metrics
            ? `
          <div class="meta-grid">
            <div class="meta-box">
              <span class="meta-label">Sesiones</span>
              <span class="meta-value">${metrics.total_sessions}</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Intentos</span>
              <span class="meta-value">${metrics.total_attempts}</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Tasa de Resolución</span>
              <span class="meta-value">${(metrics.solve_rate * 100).toFixed(1)}%</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Puntaje Promedio</span>
              <span class="meta-value">${metrics.average_score.toFixed(1)}</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Latencia Promedio</span>
              <span class="meta-value">${metrics.average_latency_ms.toFixed(0)} ms</span>
            </div>
          </div>
        `
            : `<p class="muted">Presiona "Actualizar Panel" para consultar métricas y trazas desde GET /api/v1/audit.</p>`
        }
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Casos Escalados al Docente</h2>
        </div>
        ${escalatedHtml}
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Trazas de Auditoría (TrazaAuditoria)</h2>
        </div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Step ID</th>
                <th>Agente</th>
                <th>Modelo</th>
                <th>Latencia</th>
                <th>Estado</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>${tracesHtml}</tbody>
          </table>
        </div>
      </div>
    `;

    container.querySelector("#audit-session-filter")?.addEventListener("input", (e) => {
      filterSessionId = e.target.value;
    });
    container.querySelector("#audit-status-filter")?.addEventListener("change", (e) => {
      filterStatus = e.target.value;
    });
    container.querySelector("#btn-refresh-audit")?.addEventListener("click", fetchAudit);

    container.querySelectorAll(".resolve-form").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const exId = form.dataset.exerciseId;
        const teacherId = form.querySelector("input[name='teacher_id']").value.trim();
        const teacherNote = form.querySelector("input[name='teacher_note']").value.trim();
        try {
          await resolveEscalation(exId, {
            teacher_id: teacherId,
            teacher_note: teacherNote,
          });
          await fetchAudit();
          onNotify("success", `Ejercicio ${exId} marcado como revisado por el docente.`);
        } catch (err) {
          onError(err);
        }
      });
    });
  }

  subscribe(() => render());
  render();
}
