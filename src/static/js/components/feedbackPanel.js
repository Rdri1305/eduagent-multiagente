import { escapeHtml, getState, subscribe } from "../state.js";

function renderRubricBar(label, value, max) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return `
    <div class="rubric-row">
      <div class="rubric-label">
        <span>${escapeHtml(label)}</span>
        <span>${value} / ${max}</span>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width: ${pct.toFixed(1)}%"></div>
      </div>
    </div>
  `;
}

export function initFeedbackPanel(container) {
  if (!container) return;

  function render() {
    const { lastAttempt, lastHint, activeExercise } = getState();

    if (!lastAttempt && !lastHint) {
      container.innerHTML = "";
      return;
    }

    const ev = lastAttempt?.evaluation;
    const escalated =
      lastAttempt?.escalated_to_teacher || activeExercise?.status === "ESCALATED";

    const failedCasesHtml =
      ev?.diagnostics?.failed_edge_cases?.length > 0
        ? `<ul class="list-tight">${ev.diagnostics.failed_edge_cases
            .map((fc) => `<li>${escapeHtml(fc)}</li>`)
            .join("")}</ul>`
        : `<p class="muted">Ningún caso borde fallido.</p>`;

    const readingsHtml = (lastHint?.recommended_readings || [])
      .map((r) => `<li>${escapeHtml(r)}</li>`)
      .join("");

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">4. Evaluación y Retroalimentación</h2>
          ${
            ev
              ? `<span class="badge ${ev.is_correct ? "badge-SOLVED" : "badge-ESCALATED"}">${
                  ev.is_correct ? "Aprobado" : "Requiere mejora"
                }</span>`
              : ""
          }
        </div>

        ${
          ev
            ? `
          <div class="meta-grid">
            <div class="meta-box">
              <span class="meta-label">Puntaje Total</span>
              <span class="meta-value">${ev.score} / 100</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Complejidad Detectada</span>
              <span class="meta-value">${escapeHtml(ev.detected_complexity)}</span>
            </div>
            <div class="meta-box">
              <span class="meta-label">Categoría</span>
              <span class="meta-value">${escapeHtml(ev.error_category)}</span>
            </div>
          </div>

          ${renderRubricBar("Exactitud (50%)", ev.rubric.accuracy, 50)}
          ${renderRubricBar("Razonamiento y Eficiencia (30%)", ev.rubric.reasoning, 30)}
          ${renderRubricBar("Claridad (20%)", ev.rubric.clarity, 20)}

          <div class="statement-box" style="margin-top:0.85rem;">
            <strong>Diagnóstico:</strong> ${escapeHtml(ev.diagnostics.summary)}
          </div>
          <h3 style="font-size:0.88rem; margin-bottom:0.35rem;">Casos borde fallidos</h3>
          ${failedCasesHtml}
        `
            : ""
        }

        ${
          lastHint
            ? `
          <div class="hint-box">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
              <strong>Tutor Socrático</strong>
              <span class="badge badge-intermedio">Pista Nivel ${escapeHtml(lastHint.hint_level)}</span>
            </div>
            <p style="margin-bottom:0.5rem;"><strong>Pregunta guía:</strong> ${escapeHtml(
              lastHint.socratic_question
            )}</p>
            <p style="margin-bottom:0.5rem;"><strong>Orientación:</strong> ${escapeHtml(
              lastHint.pedagogical_tip
            )}</p>
            <strong style="font-size:0.85rem;">Lecturas recomendadas:</strong>
            <ul class="list-tight" style="margin-bottom:0;">${readingsHtml}</ul>
          </div>
        `
            : ""
        }

        ${
          escalated
            ? `<div class="escalated-banner">
                Este ejercicio alcanzó el límite de intentos y fue escalado al docente para revisión humana.
              </div>`
            : ""
        }
      </div>
    `;
  }

  subscribe(() => render());
  render();
}
