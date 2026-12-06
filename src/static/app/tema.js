import { icono } from "./iconos.js";

const CLAVE = "eduagent.tema";

const oscuro = () => document.documentElement.dataset.tema === "oscuro";

// Botón para pasar de modo claro a oscuro y viceversa; la elección se recuerda.
export function botonTema(clase = "btn btn-texto") {
  return `<button type="button" class="${clase} boton-tema" data-alternar-tema aria-pressed="${oscuro()}">${
    oscuro() ? icono.sol : icono.luna
  }<span>${oscuro() ? "Modo claro" : "Modo oscuro"}</span></button>`;
}

document.addEventListener("click", (e) => {
  const boton = e.target.closest("[data-alternar-tema]");
  if (!boton) return;
  const nuevo = oscuro() ? "claro" : "oscuro";
  document.documentElement.dataset.tema = nuevo;
  try {
    localStorage.setItem(CLAVE, nuevo);
  } catch {
    // Sin almacenamiento: dura hasta recargar
  }
  document.querySelectorAll("[data-alternar-tema]").forEach((b) => {
    b.outerHTML = botonTema(b.className.replace(" boton-tema", ""));
  });
});
