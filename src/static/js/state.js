const state = {
  health: null,
  session: null,
  activeExercise: null,
  lastAttempt: null,
  lastHint: null,
  auditData: null,
  activeTab: "student",
};

const listeners = new Set();

export function getState() {
  return state;
}

export function setState(partial) {
  const prevState = { ...state };
  Object.assign(state, partial);
  for (const listener of listeners) {
    listener(state, prevState);
  }
}

export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
