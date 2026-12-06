const API_BASE = "/api/v1";

// Token del docente: solo se envía a las rutas del panel docente.
let teacherToken = null;
export function setTeacherToken(token) {
  teacherToken = token || null;
}

export class ApiError extends Error {
  constructor(status, errorCode, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = errorCode;
    this.isNotImplemented = status === 501;
  }
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(teacherToken && (path.startsWith("/audit") || path.startsWith("/teachers/me")) ? { Authorization: `Bearer ${teacherToken}` } : {}),
        ...(options.headers || {}),
      },
      ...options,
    });
  } catch {
    throw new ApiError(
      0,
      "SIN_CONEXION",
      "No hay conexión con el servidor de EduAgent. Revisa que esté encendido y vuelve a intentar."
    );
  }

  if (response.status === 501) {
    throw new ApiError(
      501,
      "NOT_IMPLEMENTED",
      "Módulo aún en desarrollo por el equipo (HTTP 501)."
    );
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message =
      data?.message ||
      (typeof data?.detail === "string" ? data.detail : null) ||
      `Error HTTP ${response.status}`;
    const errorCode = data?.error_code || `HTTP_${response.status}`;
    throw new ApiError(response.status, errorCode, message);
  }

  return data;
}

export function checkHealth() {
  return request("/health", { method: "GET" });
}

export function selectProvider(provider) {
  return request("/health/provider", {
    method: "POST",
    body: JSON.stringify({ provider }),
  });
}

export function createSession(payload) {
  return request("/sessions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getHistory(sessionId) {
  return request(`/sessions/${encodeURIComponent(sessionId)}/history`, { method: "GET" });
}

export function getCourses(studentId) {
  return request(`/students/${encodeURIComponent(studentId)}/courses`, { method: "GET" });
}

export function interpretText(payload) {
  return request("/interpret", { method: "POST", body: JSON.stringify(payload) });
}

export function sendChat(sessionId, payload) {
  return request(`/sessions/${encodeURIComponent(sessionId)}/chat`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createExercise(sessionId, payload) {
  return request(`/sessions/${encodeURIComponent(sessionId)}/exercises`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitAttempt(exerciseId, payload) {
  return request(`/exercises/${encodeURIComponent(exerciseId)}/attempts`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function requestHint(exerciseId) {
  return request(`/exercises/${encodeURIComponent(exerciseId)}/hints`, {
    method: "POST",
  });
}

export function teacherLogin(payload) {
  return request("/teachers/login", { method: "POST", body: JSON.stringify(payload) });
}

export function getAudit(filters = {}) {
  const params = new URLSearchParams();
  if (filters.session_id) params.set("session_id", filters.session_id);
  if (filters.status) params.set("status", filters.status);
  if (filters.course) params.set("course", filters.course);
  const query = params.toString();
  return request(`/audit${query ? `?${query}` : ""}`, { method: "GET" });
}

export function resolveEscalation(exerciseId, payload) {
  return request(`/audit/escalations/${encodeURIComponent(exerciseId)}/resolve`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Cursos que dictan los docentes (para que el alumno elija el suyo)
export function getCatalog() {
  return request("/courses", { method: "GET" });
}

export function updateTeacherCourses(courses) {
  return request("/teachers/me/courses", { method: "PUT", body: JSON.stringify({ courses }) });
}

export function getProgress(sessionId) {
  return request(`/sessions/${encodeURIComponent(sessionId)}/progress`, { method: "GET" });
}

export function getTeacherMe() {
  return request("/teachers/me", { method: "GET" });
}
