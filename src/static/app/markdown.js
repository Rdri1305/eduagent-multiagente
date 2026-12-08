import { escapeHtml } from "./state.js";

// Fórmulas en LaTeX: $$...$$ y \[...\] en bloque; $...$ y \(...\) en línea.
// El $ en línea exige texto pegado a ambos lados y no va seguido de un dígito,
// para no confundir precios como "$5 y $10" con una fórmula.
const MATH_RE = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$([^\s$](?:[^$\n]*?[^\s$\\])?)\$(?!\d)/g;

function renderMath(tex, display) {
  const katex = globalThis.katex;
  if (!katex) {
    return escapeHtml(display ? `$$${tex}$$` : `$${tex}$`);
  }
  return katex.renderToString(tex.trim(), { displayMode: display, throwOnError: false, output: "html" });
}

// Saca código y fórmulas del texto antes de escaparlo, para que el escape de
// HTML y el markdown no rompan los "&" de una matriz ni los "*" de un producto.
function protect(text, { code }) {
  const saved = [];
  const keep = (html) => `\u0000P${saved.push(html) - 1}\u0000`;
  let raw = String(text ?? "");
  if (code) {
    raw = raw
      .replace(/```[a-zA-Z0-9_-]*\r?\n([\s\S]*?)```/g, (_, c) =>
        keep(`<pre class="md-code-block"><code>${escapeHtml(c.replace(/\n$/, ""))}</code></pre>`))
      .replace(/`([^`\n]+)`/g, (_, c) => keep(`<code>${escapeHtml(c)}</code>`));
  }
  raw = raw.replace(MATH_RE, (_, block, bracket, paren, inline) =>
    keep(renderMath(block ?? bracket ?? paren ?? inline, block !== undefined || bracket !== undefined)));
  const restore = (html) => html.replace(/\u0000P(\d+)\u0000/g, (_, i) => saved[Number(i)]);
  return { safe: escapeHtml(raw), restore };
}

export function formatMarkdown(text) {
  const { safe, restore } = protect(text, { code: true });
  const out = safe
    .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
    .replace(/^###\s+(.+)$/gm, "<h4>$1</h4>")
    .replace(/^##\s+(.+)$/gm, "<h3>$1</h3>")
    .replace(/^#\s+(.+)$/gm, "<h3>$1</h3>");
  return restore(out);
}

// Texto corto (pistas, diagnóstico, condiciones): solo escape y fórmulas.
export function formatInline(text) {
  const { safe, restore } = protect(text, { code: false });
  return restore(safe);
}
