import { createExercise, createSession } from "../apiClient.js";
import { escapeHtml, getState, setState, subscribe } from "../state.js";

export function initSessionPanel(container, { onNotify, onError }) {
  if (!container) return;

  function render() {
    const { session } = getState();
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">1. Sesión de Práctica</h2>
          ${
            session
              ? `<span class="badge badge-${escapeHtml(session.current_difficulty)}">${escapeHtml(
                  session.current_difficulty
                )}</span>`
              : ""
          }
        </div>

        <form id="session-form">
          <div class="form-group">
            <label for="student-name">Nombre del estudiante</label>
            <input id="student-name" type="text" required minlength="2" maxlength="120" placeholder="Ej. Rodrigo Nuñez" />
          </div>
          <div class="form-group">
            <label for="student-email">Correo institucional</label>
            <input id="student-email" type="email" required placeholder="ej. 202411183@urp.edu.pe" />
          </div>
          <div class="form-group">
            <label for="initial-difficulty">Dificultad inicial</label>
            <select id="initial-difficulty">
              <option value="basico" selected>Básico</option>
              <option value="intermedio">Intermedio</option>
              <option value="avanzado">Avanzado</option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary btn-block">Iniciar Sesión</button>
        </form>

        ${
          session
            ? `<div class="meta-box" style="margin-top: 0.9rem;">
                <span class="meta-label">Sesión activa</span>
                <span class="meta-value" style="font-size: 0.78rem; word-break: break-all;">${escapeHtml(
                  session.session_id
                )}</span>
              </div>`
            : `<p class="muted" style="margin-top: 0.75rem;">Inicia una sesión para habilitar la generación de retos.</p>`
        }
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">2. Solicitar Reto</h2>
        </div>

        <form id="exercise-form">
          <div class="form-group">
            <label for="exercise-topic">Tema (Estructuras de Datos)</label>
            <select id="exercise-topic" required>
              <option value="Árboles Binarios" selected>Árboles Binarios</option>
              <option value="Árboles Binarios de Búsqueda (BST)">Árboles Binarios de Búsqueda (BST)</option>
              <option value="Listas Enlazadas">Listas Enlazadas</option>
              <option value="Pilas y Colas">Pilas y Colas</option>
              <option value="Grafos (BFS / DFS)">Grafos (BFS / DFS)</option>
              <option value="Tablas Hash">Tablas Hash</option>
              <option value="Montículos (Heaps)">Montículos (Heaps)</option>
              <option value="Recursión y Divide y Vencerás">Recursión y Divide y Vencerás</option>
            </select>
          </div>

          <div class="form-group">
            <label for="exercise-difficulty">Dificultad</label>
            <select id="exercise-difficulty">
              <option value="">Automática (adaptativa)</option>
              <option value="basico">Básico</option>
              <option value="intermedio">Intermedio</option>
              <option value="avanzado">Avanzado</option>
            </select>
          </div>

          <button type="submit" class="btn btn-secondary btn-block" ${
            session ? "" : "disabled"
          }>Generar Ejercicio</button>
        </form>
      </div>
    `;

    const sessionForm = container.querySelector("#session-form");
    sessionForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = sessionForm.querySelector("button[type='submit']");
      btn.disabled = true;
      try {
        const data = await createSession({
          student_name: container.querySelector("#student-name").value.trim(),
          student_email: container.querySelector("#student-email").value.trim(),
          initial_difficulty: container.querySelector("#initial-difficulty").value,
        });
        setState({
          session: data,
          activeExercise: null,
          lastAttempt: null,
          lastHint: null,
        });
        onNotify("success", `Sesión iniciada (${data.current_difficulty}).`);
      } catch (err) {
        onError(err);
      } finally {
        btn.disabled = false;
      }
    });

    const exerciseForm = container.querySelector("#exercise-form");
    exerciseForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const currentSession = getState().session;
      if (!currentSession) return;
      const btn = exerciseForm.querySelector("button[type='submit']");
      btn.disabled = true;
      try {
        const diff = container.querySelector("#exercise-difficulty").value;
        const payload = {
          topic: container.querySelector("#exercise-topic").value.trim(),
        };
        if (diff) payload.difficulty = diff;

        const exercise = await createExercise(currentSession.session_id, payload);
        setState({
          activeExercise: exercise,
          lastAttempt: null,
          lastHint: null,
        });
        onNotify("success", `Ejercicio ${exercise.exercise_id} generado.`);
      } catch (err) {
        onError(err);
      } finally {
        btn.disabled = false;
      }
    });
  }

  subscribe((state, prevState) => {
    if (state.session !== prevState?.session) {
      render();
    }
  });
  render();
}
