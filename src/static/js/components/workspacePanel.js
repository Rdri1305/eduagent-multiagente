import { requestHint, submitAttempt } from "../apiClient.js";
import { escapeHtml, getState, setState, subscribe } from "../state.js";

function formatMarkdown(text) {
  const safe = escapeHtml(text || "");
  const codeBlocks = [];
  let out = safe.replace(/```[a-zA-Z0-9_-]*\r?\n([\s\S]*?)```/g, (_, code) => {
    const idx = codeBlocks.length;
    codeBlocks.push(`<pre class="md-code-block"><code>${code.replace(/\n$/, "")}</code></pre>`);
    return `\u0000CODEBLOCK_${idx}\u0000`;
  });

  out = out
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
    .replace(/^###\s+(.+)$/gm, "<h4>$1</h4>")
    .replace(/^##\s+(.+)$/gm, "<h3>$1</h3>")
    .replace(/^#\s+(.+)$/gm, "<h3>$1</h3>");

  return out.replace(/\u0000CODEBLOCK_(\d+)\u0000/g, (_, idx) => codeBlocks[Number(idx)]);
}

export function initWorkspacePanel(container, { onNotify, onError }) {
  if (!container) return;

  let draftCode = "";
  let lastExerciseId = null;

  function render() {
    const { activeExercise } = getState();

    if (!activeExercise) {
      container.innerHTML = `
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">3. Área de Resolución</h2>
          </div>
          <p class="muted">Aún no hay un ejercicio activo. Inicia sesión y solicita un reto desde el panel izquierdo.</p>
        </div>
      `;
      return;
    }

    if (activeExercise.exercise_id !== lastExerciseId) {
      draftCode = "";
      lastExerciseId = activeExercise.exercise_id;
    }

    const isActive = activeExercise.status === "ACTIVE";
    const hintsMaxed = activeExercise.hints_given >= 3;
    const sampleRows = (activeExercise.sample_cases || [])
      .map(
        (sc) => `
        <tr>
          <td><code>${escapeHtml(sc.in)}</code></td>
          <td><code>${escapeHtml(sc.out)}</code></td>
        </tr>`
      )
      .join("");

    const constraintsHtml = (activeExercise.constraints || [])
      .map((c) => `<li>${escapeHtml(c)}</li>`)
      .join("");

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">${escapeHtml(activeExercise.exercise_id)} — ${escapeHtml(
              activeExercise.topic
            )}</h2>
          </div>
          <div style="display:flex; gap:0.4rem; flex-wrap:wrap;">
            <span class="badge badge-${escapeHtml(activeExercise.difficulty)}">${escapeHtml(
              activeExercise.difficulty
            )}</span>
            <span class="badge badge-${escapeHtml(activeExercise.status)}">${escapeHtml(
              activeExercise.status
            )}</span>
          </div>
        </div>

        <div class="meta-grid">
          <div class="meta-box">
            <span class="meta-label">Intentos usados</span>
            <span class="meta-value">${activeExercise.attempts_count} / 3</span>
          </div>
          <div class="meta-box">
            <span class="meta-label">Pistas entregadas</span>
            <span class="meta-value">${activeExercise.hints_given} / 3</span>
          </div>
        </div>

        <div class="statement-box">${formatMarkdown(activeExercise.statement)}</div>

        <h3 style="font-size:0.88rem; margin-bottom:0.4rem;">Restricciones</h3>
        <ul class="list-tight">${constraintsHtml}</ul>

        <h3 style="font-size:0.88rem; margin-bottom:0.4rem;">Casos de ejemplo</h3>
        <table>
          <thead>
            <tr>
              <th>Entrada</th>
              <th>Salida esperada</th>
            </tr>
          </thead>
          <tbody>${sampleRows}</tbody>
        </table>

        <div class="form-group">
          <label for="source-code-input">Tu solución (código o pseudocódigo — máx. 8000 caracteres)</label>
          <textarea
            id="source-code-input"
            class="code-editor"
            maxlength="8000"
            placeholder="def solve(...):&#10;    # Escribe aquí tu solución"
            ${isActive ? "" : "disabled"}
          >${escapeHtml(draftCode)}</textarea>
          <div class="char-counter"><span id="char-count">${draftCode.length}</span> / 8000</div>
        </div>

        <div class="btn-row">
          <button id="btn-submit-attempt" type="button" class="btn btn-primary" ${
            isActive ? "" : "disabled"
          }>Enviar Solución</button>
          <button id="btn-request-hint" type="button" class="btn btn-warning" ${
            isActive && !hintsMaxed ? "" : "disabled"
          }>Pedir Pista (${activeExercise.hints_given}/3)</button>
        </div>
      </div>
    `;

    const textarea = container.querySelector("#source-code-input");
    const counter = container.querySelector("#char-count");
    textarea?.addEventListener("input", () => {
      draftCode = textarea.value;
      if (counter) counter.textContent = String(draftCode.length);
    });

    const btnAttempt = container.querySelector("#btn-submit-attempt");
    btnAttempt?.addEventListener("click", async () => {
      const code = draftCode.trim();
      if (!code) {
        onNotify("warning", "Escribe tu código antes de enviar el intento.");
        return;
      }
      btnAttempt.disabled = true;
      try {
        const res = await submitAttempt(activeExercise.exercise_id, { source_code: code });
        const current = getState();
        const updatedSession = current.session
          ? { ...current.session, current_difficulty: res.next_recommended_difficulty }
          : null;

        const nextHints = res.feedback
          ? Math.max(activeExercise.hints_given, res.feedback.hint_level)
          : activeExercise.hints_given;

        setState({
          session: updatedSession,
          activeExercise: {
            ...activeExercise,
            attempts_count: res.attempt_number,
            hints_given: nextHints,
            status: res.exercise_status,
          },
          lastAttempt: res,
          lastHint: res.feedback || null,
        });
        onNotify(
          res.evaluation.is_correct ? "success" : "info",
          res.evaluation.is_correct
            ? "¡Solución aprobada!"
            : `Intento ${res.attempt_number} evaluado (${res.evaluation.score}/100).`
        );
      } catch (err) {
        onError(err);
      } finally {
        btnAttempt.disabled = false;
      }
    });

    const btnHint = container.querySelector("#btn-request-hint");
    btnHint?.addEventListener("click", async () => {
      btnHint.disabled = true;
      try {
        const res = await requestHint(activeExercise.exercise_id);
        setState({
          activeExercise: {
            ...activeExercise,
            hints_given: res.hints_given,
          },
          lastHint: res.feedback,
        });
        onNotify("info", `Pista Nivel ${res.feedback.hint_level} entregada.`);
      } catch (err) {
        onError(err);
      } finally {
        btnHint.disabled = false;
      }
    });
  }

  subscribe((state, prevState) => {
    if (
      state.activeExercise !== prevState?.activeExercise ||
      state.lastAttempt !== prevState?.lastAttempt ||
      state.lastHint !== prevState?.lastHint
    ) {
      render();
    }
  });
  render();
}
