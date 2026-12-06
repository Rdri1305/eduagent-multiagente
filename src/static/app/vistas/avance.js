import { getProgress } from "../apiClient.js";
import { icono } from "../iconos.js";
import { escapeHtml, getState } from "../state.js";

const DIAS = ["D", "L", "M", "M", "J", "V", "S"];
const NIVEL = { basico: "Recién empiezo", intermedio: "Lo voy entendiendo", avanzado: "Lo domino" };
const APRUEBA = 11; // De 20

const a20 = (puntaje) => Math.round(puntaje / 5);
const reducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function contar(el, hasta) {
  if (reducido() || !hasta) {
    el.textContent = hasta;
    return;
  }
  const inicio = performance.now();
  const paso = (t) => {
    const p = Math.min(1, (t - inicio) / 800);
    el.textContent = Math.round(hasta * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}

// Gráfico de notas (de 0 a 20) en el tiempo, con la línea de aprobado
function grafico(puntos) {
  const W = 640, H = 220, M = { i: 34, d: 14, a: 14, b: 26 };
  const ancho = W - M.i - M.d, alto = H - M.a - M.b;
  const x = (i) => M.i + (puntos.length === 1 ? ancho / 2 : (i / (puntos.length - 1)) * ancho);
  const y = (n) => M.a + alto - (n / 20) * alto;
  const notas = puntos.map((p) => a20(p.score));
  const linea = notas.map((n, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(n).toFixed(1)}`).join(" ");
  const area = `${linea} L${x(notas.length - 1).toFixed(1)} ${y(0)} L${x(0).toFixed(1)} ${y(0)} Z`;
  const guias = [0, 5, 10, 15, 20]
    .map((n) => `<line x1="${M.i}" x2="${W - M.d}" y1="${y(n)}" y2="${y(n)}" class="guia"/><text x="${M.i - 8}" y="${y(n) + 4}" class="eje">${n}</text>`)
    .join("");
  return `<svg viewBox="0 0 ${W} ${H}" class="grafico" role="img" aria-label="Tus notas: ${notas.join(", ")} de 20">
    ${guias}
    <line x1="${M.i}" x2="${W - M.d}" y1="${y(APRUEBA)}" y2="${y(APRUEBA)}" class="aprueba"/>
    <text x="${M.i + 6}" y="${y(APRUEBA) - 6}" class="aprueba-texto">aprueba con 11</text>
    <path d="${area}" class="area"/>
    <path d="${linea}" class="linea" pathLength="1"/>
    ${notas
      .map(
        (n, i) => `<g class="punto${n >= APRUEBA ? " ok" : ""}" style="--i:${i}"><circle cx="${x(i)}" cy="${y(n)}" r="5.5"/>
        <title>${escapeHtml(puntos[i].topic)}: ${n}/20</title></g>`
      )
      .join("")}
  </svg>`;
}

export function initAvance(el, { onError, ir }) {
  let cargado = false;

  async function cargar() {
    const { session } = getState();
    if (!cargado) el.innerHTML = `<header class="encabezado"><h1>Mi avance</h1><p>Cargando tu progreso...</p></header>`;
    let p;
    try {
      p = await getProgress(session.session_id);
    } catch (err) {
      onError(err);
      return;
    }
    const primera = !cargado;
    cargado = true;
    const vacio = !p.exercises && !p.questions;

    el.innerHTML = `
      <header class="encabezado encabezado-avance">
        <div>
          <h1>Mi avance</h1>
          <p>${escapeHtml(p.course)}. Tu nivel: <b>${NIVEL[p.current_difficulty] || p.current_difficulty}</b></p>
        </div>
      </header>
      ${vacio ? `
      <div class="hoja vacio-avance">
        <div class="vacio-icono">${icono.actividad}</div>
        <h2>Tu progreso aparecerá aquí</h2>
        <p>Haz tu primer ejercicio o pregúntale algo al tutor. Cada día que estudies suma a tu racha.</p>
        <div class="botones">
          <button type="button" class="btn btn-tinta" data-ir="practicar">${icono.practicar}Hacer un ejercicio</button>
          <button type="button" class="btn btn-borde" data-ir="estudiar">${icono.chat}Preguntar al tutor</button>
        </div>
      </div>` : ""}
      <div class="avance-grid${primera ? " entra" : ""}">
        <div class="hoja tarjeta-racha">
          <div class="racha-cifra"><span class="fuego" aria-hidden="true">🔥</span><b data-contar="${p.streak_days}">0</b></div>
          <p>${p.streak_days === 1 ? "día seguido estudiando" : "días seguidos estudiando"}</p>
          <ol class="semana" aria-label="Días que estudiaste esta semana">
            ${p.week
              .map((d, i) => {
                const f = new Date(`${d.date}T12:00:00`);
                const esHoy = i === p.week.length - 1;
                return `<li class="${d.active ? "activo" : ""}${esHoy ? " hoy" : ""}" style="--i:${i}" title="${f.toLocaleDateString("es-PE", { weekday: "long", day: "numeric", month: "long" })}${d.active ? ": estudiaste" : ""}"><span>${DIAS[f.getDay()]}</span><i></i></li>`;
              })
              .join("")}
          </ol>
          <small>${p.week[p.week.length - 1].active ? "Hoy ya estudiaste. ¡Sigue así!" : p.streak_days ? "Estudia hoy para no perder tu racha." : "Estudia hoy para empezar una racha."}</small>
        </div>

        <div class="hoja tarjeta-promedio">
          <h2>Nota promedio</h2>
          ${p.average_score == null
            ? `<p class="sin-dato">Todavía no envías respuestas.</p>`
            : `<div class="promedio ${a20(p.average_score) >= APRUEBA ? "ok" : "bajo"}">
                <b data-contar="${a20(p.average_score)}">0</b><span>/20</span>
              </div>
              <p>Tu mejor nota: <b>${a20(p.best_score)}/20</b></p>`}
        </div>

        <div class="hoja tarjeta-numeros">
          <div><b data-contar="${p.solved}">0</b><span>${p.solved === 1 ? "ejercicio aprobado" : "ejercicios aprobados"}</span><small>de ${p.exercises}</small></div>
          <div><b data-contar="${p.attempts}">0</b><span>${p.attempts === 1 ? "respuesta enviada" : "respuestas enviadas"}</span></div>
          <div><b data-contar="${p.questions}">0</b><span>${p.questions === 1 ? "pregunta al tutor" : "preguntas al tutor"}</span></div>
        </div>

        <div class="hoja tarjeta-grafico">
          <div class="tarjeta-cabeza">
            <h2>Tus notas</h2>
            ${p.scores.length ? `<span>${p.scores.length === 1 ? "1 respuesta corregida" : `últimas ${p.scores.length} respuestas`}</span>` : ""}
          </div>
          ${p.scores.length
            ? grafico(p.scores)
            : `<p class="sin-dato">Cuando envíes respuestas en Practicar, aquí verás cómo mejoran tus notas.</p>`}
        </div>

        <div class="hoja tarjeta-temas">
          <div class="tarjeta-cabeza">
            <h2>Temas que practicaste</h2>
            <button type="button" class="btn btn-texto" data-ir="practicar">Practicar otro ${icono.flecha}</button>
          </div>
          ${p.topics.length
            ? `<ul class="temas">${p.topics
                .map((t, i) => {
                  const mejor = t.best_score == null ? null : a20(t.best_score);
                  const estado = t.solved ? ["Dominado", "ok"] : mejor == null ? ["Sin respuesta", ""] : ["En práctica", "medio"];
                  return `<li style="--i:${i}">
                    <div class="tema-nombre"><b>${escapeHtml(t.topic)}</b><span>${t.exercises} ${t.exercises === 1 ? "ejercicio" : "ejercicios"}</span></div>
                    <div class="tema-barra" aria-hidden="true"><span class="${estado[1]}" style="--v:${(mejor ?? 0) / 20}"></span></div>
                    <span class="etiqueta ${estado[1]}">${mejor == null ? estado[0] : `${estado[0]}: ${mejor}/20`}</span>
                  </li>`;
                })
                .join("")}</ul>`
            : `<p class="sin-dato">Aún no practicas ningún tema.</p>`}
        </div>
      </div>`;

    el.querySelectorAll("[data-contar]").forEach((b) => (primera ? contar(b, Number(b.dataset.contar)) : (b.textContent = b.dataset.contar)));
    if (!primera) el.querySelector(".grafico")?.classList.add("quieto");
  }

  el.addEventListener("click", (e) => {
    const b = e.target.closest("[data-ir]");
    if (b) ir(b.dataset.ir);
  });

  return {
    mostrar: () => {
      cargado = false; // Cada vez que entra, se anima de nuevo con los datos al día
      cargar();
    },
  };
}
