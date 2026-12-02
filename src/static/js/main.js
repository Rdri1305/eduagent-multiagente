import { checkHealth, selectProvider } from "./apiClient.js";
import { setState, subscribe } from "./state.js";
import { initSessionPanel } from "./components/sessionPanel.js";
import { initWorkspacePanel } from "./components/workspacePanel.js";
import { initFeedbackPanel } from "./components/feedbackPanel.js";
import { initTeacherPanel } from "./components/teacherPanel.js";

function showToast(type, message) {
  const toast = document.getElementById("global-toast");
  if (!toast) return;
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
}

function handleApiError(err) {
  if (err?.isNotImplemented) {
    showToast("warning", err.message);
    return;
  }
  showToast("error", err?.message || "Ocurrió un error inesperado.");
}

function setupTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  const views = {
    student: document.getElementById("view-student"),
    teacher: document.getElementById("view-teacher"),
  };

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      buttons.forEach((b) => b.classList.toggle("active", b === btn));
      Object.entries(views).forEach(([key, el]) => {
        if (el) el.classList.toggle("active", key === target);
      });
      setState({ activeTab: target });
    });
  });
}

function renderHealthUI(data) {
  const pill = document.getElementById("health-pill");
  const text = document.getElementById("health-text");
  const selector = document.getElementById("provider-selector");

  const providers = data?.providers || {};
  const gem = providers.gemini || {};
  const grq = providers.groq || {};

  const parts = [];
  if (gem.configured) {
    parts.push(`Gemini: ${gem.rate_limits_429 ? `${gem.rate_limits_429}×429` : `${gem.requests_ok || 0} ok`}`);
  } else {
    parts.push("Gemini: sin clave");
  }

  if (grq.configured) {
    if (grq.remaining_requests != null && grq.limit_requests != null) {
      parts.push(`Groq: ${grq.remaining_requests}/${grq.limit_requests} req`);
    } else {
      parts.push(`Groq: ${grq.requests_ok || 0} ok`);
    }
  } else {
    parts.push("Groq: sin clave");
  }

  if (pill && text) {
    pill.className = "health-pill health-ok";
    text.textContent = `API OK · ${parts.join(" | ")}`;
    pill.title = `Proveedor activo: ${data.selected_provider || "auto"}\nGemini (${gem.primary_model || data.primary_model})\nGroq (${grq.primary_model || "N/A"})`;
  }

  if (selector) {
    selector.value = data.selected_provider || "auto";
    const optGem = selector.querySelector('option[value="gemini"]');
    const optGroq = selector.querySelector('option[value="groq"]');
    if (optGem) optGem.disabled = !gem.configured;
    if (optGroq) optGroq.disabled = !grq.configured;
  }
}

async function loadHealth() {
  const pill = document.getElementById("health-pill");
  const text = document.getElementById("health-text");
  try {
    const data = await checkHealth();
    setState({ health: data });
    renderHealthUI(data);
  } catch (err) {
    if (pill && text) {
      pill.className = "health-pill health-error";
      text.textContent = "API sin conexión";
    }
    handleApiError(err);
  }
}

function setupProviderSelector() {
  const selector = document.getElementById("provider-selector");
  if (!selector) return;
  selector.addEventListener("change", async () => {
    try {
      const data = await selectProvider(selector.value);
      setState({ health: data });
      renderHealthUI(data);
      showToast("info", `Proveedor IA cambiado a: ${selector.value.toUpperCase()}`);
    } catch (err) {
      handleApiError(err);
      loadHealth();
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupTabs();
  setupProviderSelector();

  const callbacks = {
    onNotify: showToast,
    onError: handleApiError,
  };

  initSessionPanel(document.getElementById("session-panel"), callbacks);
  initWorkspacePanel(document.getElementById("workspace-panel"), callbacks);
  initFeedbackPanel(document.getElementById("feedback-panel"));
  initTeacherPanel(document.getElementById("teacher-panel"), callbacks);

  subscribe((state, prevState) => {
    if (
      state.activeExercise !== prevState?.activeExercise ||
      state.lastAttempt !== prevState?.lastAttempt ||
      state.lastHint !== prevState?.lastHint
    ) {
      loadHealth();
    }
  });

  loadHealth();
});
