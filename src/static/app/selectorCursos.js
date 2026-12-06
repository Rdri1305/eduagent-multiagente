import { interpretar } from "./interpretar.js";
import { escapeHtml } from "./state.js";

// Campo para elegir varios cursos (los que enseña un docente).
// Corrige lo que se escribe ("fisik 2" -> "Física II") antes de agregarlo.
export function selectorCursos(caja, { iniciales = [], catalogo = [], max = 8, id = "nuevo-curso" } = {}) {
  let cursos = [...iniciales];
  let sugeridos = [...catalogo];
  let recien = null; // Solo el curso recién agregado entra con animación
  caja.classList.add("selector-cursos");
  caja.innerHTML = `
    <ul class="cursos-elegidos" aria-live="polite"></ul>
    <div class="fila-curso">
      <input id="${id}" type="text" maxlength="80" placeholder="Escribe un curso y presiona Enter" autocomplete="off" />
      <button type="button" class="btn btn-borde" data-agregar>Agregar</button>
    </div>
    <div class="eleccion" hidden></div>
    <div class="cursos-sugeridos" hidden><span>Cursos que ya existen:</span><div class="opciones"></div></div>`;
  const $ = (s) => caja.querySelector(s);
  const entrada = $("input");
  const clave = (t) => t.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

  function pintar() {
    $(".cursos-elegidos").innerHTML = cursos
      .map((c, i) => `<li class="ficha${c === recien ? " nueva" : ""}"><span>${escapeHtml(c)}</span><button type="button" data-quitar="${i}" aria-label="Quitar ${escapeHtml(c)}">×</button></li>`)
      .join("");
    const libres = sugeridos.filter((c) => !cursos.some((x) => clave(x) === clave(c)));
    $(".cursos-sugeridos").hidden = !libres.length || cursos.length >= max;
    $(".cursos-sugeridos .opciones").innerHTML = libres
      .map((c) => `<button type="button" class="opcion" data-sugerido="${escapeHtml(c)}">+ ${escapeHtml(c)}</button>`)
      .join("");
    recien = null;
    entrada.disabled = cursos.length >= max;
    entrada.placeholder = cursos.length >= max ? `Máximo ${max} cursos` : cursos.length ? "Agrega otro curso" : "Escribe un curso y presiona Enter";
  }

  function poner(nombre) {
    if (!cursos.some((x) => clave(x) === clave(nombre))) {
      cursos.push(nombre);
      recien = nombre;
    }
    pintar();
  }

  async function agregar() {
    const texto = entrada.value.trim();
    if (texto.length < 2) return entrada.focus();
    const boton = $("[data-agregar]");
    boton.disabled = true;
    boton.textContent = "Revisando...";
    try {
      const elegido = await interpretar(texto, { tipo: "materia", caja: $(".eleccion") });
      if (!elegido) return entrada.select();
      entrada.value = "";
      poner(elegido.valor);
      entrada.focus();
    } finally {
      boton.disabled = false;
      boton.textContent = "Agregar";
    }
  }

  caja.addEventListener("click", (e) => {
    const q = e.target.closest("[data-quitar]");
    if (q) {
      cursos.splice(Number(q.dataset.quitar), 1);
      pintar();
      return;
    }
    const s = e.target.closest("[data-sugerido]");
    if (s) return poner(s.dataset.sugerido);
    if (e.target.closest("[data-agregar]")) agregar();
  });
  entrada.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      agregar();
    }
  });
  pintar();

  return {
    valores: () => [...cursos],
    pendiente: () => entrada.value.trim(),
    agregarPendiente: agregar,
    enfocar: () => entrada.focus(),
    setCatalogo(lista) {
      sugeridos = [...lista];
      pintar();
    },
  };
}
