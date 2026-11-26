import { checkHealth } from "./apiClient.js";
import { setState } from "./state.js";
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

async function loadHealth() {
  const pill = document.getElementById("health-pill");
  const text = document.getElementById("health-text");
  try {
    const data = await checkHealth();
    setState({ health: data });
    if (pill && text) {
      pill.className = "health-pill health-ok";
      text.textContent = `API OK · ${data.primary_model} (respaldo: ${data.fallback_model})`;
    }
  } catch (err) {
    if (pill && text) {
      pill.className = "health-pill health-error";
      text.textContent = "API sin conexión";
    }
    handleApiError(err);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  setupTabs();

  const callbacks = {
    onNotify: showToast,
    onError: handleApiError,
  };

  initSessionPanel(document.getElementById("session-panel"), callbacks);
  initWorkspacePanel(document.getElementById("workspace-panel"), callbacks);
  initFeedbackPanel(document.getElementById("feedback-panel"));
  initTeacherPanel(document.getElementById("teacher-panel"), callbacks);

  loadHealth();
});
