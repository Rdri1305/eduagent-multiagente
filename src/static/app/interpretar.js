import { interpretText } from "./apiClient.js";
import { escapeHtml } from "./state.js";

// Entiende lo que escribió el estudiante ("mate discrtw" -> "Matemática Discreta").
// Si no está seguro, muestra opciones en `caja` y espera a que elija.
// Si el servicio falla, sigue con el texto original: nunca bloquea al estudiante.
export async function interpretar(texto, { tipo, materia, caja }) {
  let r;
  try {
    r = await interpretText({ text: texto, kind: tipo, course: materia || null });
  } catch {
    return { valor: texto, corregido: false };
  }
  if (r.confident) return { valor: r.corrected, corregido: r.corrected !== texto };

  caja.hidden = false;
  caja.innerHTML = `
    <p><b>¿Te refieres a...?</b></p>
    <div class="opciones">
      ${r.suggestions.map((s) => `<button type="button" class="opcion" data-valor="${escapeHtml(s)}">${escapeHtml(s)}</button>`).join("")}
    </div>
    <button type="button" class="btn btn-texto" data-valor="${escapeHtml(texto)}">Usar «${escapeHtml(texto)}» como lo escribí</button>`;
  caja.querySelector("button")?.focus();
  return new Promise((resolve) => {
    caja.addEventListener("click", function elegir(e) {
      const b = e.target.closest("[data-valor]");
      if (!b) return;
      caja.removeEventListener("click", elegir);
      caja.hidden = true;
      caja.innerHTML = "";
      resolve({ valor: b.dataset.valor, corregido: b.dataset.valor !== texto });
    });
  });
}
