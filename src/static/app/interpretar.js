import { interpretText } from "./apiClient.js";
import { escapeHtml } from "./state.js";

// Entiende lo que escribió el estudiante ("mate discrtw" -> "Matemática Discreta").
// Si no está seguro, muestra opciones en `caja` y espera a que elija.
// Si no reconoce el texto, lo dice y devuelve null (hay que corregirlo antes de seguir).
// Si el servicio falla, sigue con el texto original: nunca bloquea al estudiante.
export async function interpretar(texto, { tipo, materia, caja }) {
  let r;
  try {
    r = await interpretText({ text: texto, kind: tipo, course: materia || null });
  } catch {
    return { valor: texto, corregido: false };
  }
  if (r.recognized === false && tipo !== "materia") return { valor: texto, corregido: false };
  if (r.recognized === false) {
    caja.hidden = false;
    caja.classList.add("no-reconocido");
    caja.innerHTML = `<p><b>No reconozco «${escapeHtml(texto)}» como materia.</b> Revisa cómo la escribiste o elige uno de los cursos de la lista.</p>`;
    return null;
  }
  caja.classList.remove("no-reconocido");
  if (r.confident) {
    caja.hidden = true;
    return { valor: r.corrected, corregido: r.corrected !== texto };
  }

  caja.hidden = false;
  caja.innerHTML = `
    <p><b>¿Te refieres a...?</b></p>
    <div class="opciones">
      ${r.suggestions.map((s) => `<button type="button" class="opcion" data-valor="${escapeHtml(s)}">${escapeHtml(s)}</button>`).join("")}
    </div>`;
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
