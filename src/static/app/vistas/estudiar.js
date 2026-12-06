import { sendChat } from "../apiClient.js";
import { icono } from "../iconos.js";
import { formatMarkdown } from "../markdown.js";
import { createScreenShare, toJpeg } from "../screenShare.js";
import { escapeHtml, getState, setState } from "../state.js";

async function leerImagen(archivo) {
  const bitmap = await createImageBitmap(archivo);
  return toJpeg(bitmap, bitmap.width, bitmap.height);
}

export function initEstudiar(el, { onNotify, onError, ir }) {
  const { session } = getState();
  const sugerencias = [
    `Explícame lo más importante de ${session.course}`,
    "Tengo una tarea y no sé por dónde empezar",
    "Ponme un ejercicio para practicar",
  ];
  const primerNombre = (session.student_name || "").trim().split(/\s+/)[0];
  let mensajes = [];
  let imagen = null;
  let ocupado = false;
  let pintadas = 0; // Solo los mensajes nuevos entran con animación
  const pantalla = createScreenShare(pintarPantalla);

  el.innerHTML = `
    <header class="encabezado">
      <h1>${escapeHtml(session.course)}</h1>
      <p>Pregúntame lo que no entiendas. Te doy pistas para que llegues tú a la respuesta.</p>
    </header>
    <div class="hoja chat">
      <div class="conversacion" id="conversacion" aria-live="polite"></div>
      <div>
        <div class="sugerencias" id="sugerencias">
          ${sugerencias.map((s) => `<button type="button" class="opcion" data-texto="${escapeHtml(s)}">${escapeHtml(s)}</button>`).join("")}
        </div>
        <form class="redactor" id="redactor">
          <div class="adjunto" id="adjunto" hidden></div>
          <label for="mensaje" class="visualmente-oculto" hidden>Tu mensaje</label>
          <textarea id="mensaje" rows="2" maxlength="2000" placeholder="Escribe tu duda o pega tu tarea"></textarea>
          <div class="acciones">
            <button type="button" class="btn btn-borde" id="btn-imagen">${icono.imagen}Subir imagen</button>
            <button type="button" class="btn btn-borde" id="btn-pantalla">${icono.pantalla}Compartir pantalla</button>
            <button type="button" class="btn btn-resaltar" id="btn-respuesta">${icono.respuesta}Ver respuesta</button>
            <button type="submit" class="btn btn-tinta" id="btn-enviar">Enviar ${icono.enviar}</button>
            <input type="file" id="archivo" accept="image/*" hidden />
          </div>
        </form>
      </div>
    </div>`;

  const $ = (s) => el.querySelector(s);
  const entrada = $("#mensaje");

  function pintar() {
    const lista = mensajes.length
      ? mensajes
      : [{ rol: "tutor", texto: `Hola${primerNombre ? `, ${primerNombre}` : ""}. ¿Qué tema de ${session.course} quieres repasar hoy? Puedes escribir tu duda o subir una foto de tu tarea.` }];
    $("#conversacion").innerHTML =
      lista
        .map(
          (m, i) => `<div class="burbuja ${m.rol}${i >= pintadas ? " nueva" : ""}">${m.imagen ? `<img src="${m.imagen}" alt="Imagen enviada" />` : ""}${
            m.rol === "tutor" ? formatMarkdown(m.texto) : escapeHtml(m.texto)
          }${m.ejercicio ? `<br /><button type="button" class="btn btn-tinta" data-ir-ejercicio>${icono.practicar}Ir al ejercicio</button>` : ""}</div>`
        )
        .join("") +
      (ocupado
        ? `<div class="burbuja tutor pensando" aria-label="El tutor está escribiendo"><span></span><span></span><span></span></div>`
        : "");
    pintadas = lista.length;
    $("#sugerencias").hidden = mensajes.length > 0;
    const conv = $("#conversacion");
    conv.scrollTop = conv.scrollHeight;
    $("#btn-enviar").disabled = ocupado;
    $("#btn-respuesta").disabled = ocupado;
  }

  function pintarAdjunto() {
    const caja = $("#adjunto");
    caja.hidden = !imagen;
    caja.innerHTML = imagen
      ? `<img src="${imagen}" alt="Imagen por enviar" /><span>Se enviará con tu mensaje</span>
         <button type="button" class="btn btn-texto" id="quitar">Quitar</button>`
      : "";
    caja.querySelector("#quitar")?.addEventListener("click", () => {
      imagen = null;
      pintarAdjunto();
    });
  }

  function pintarPantalla() {
    const activa = pantalla.isActive();
    $("#btn-pantalla").innerHTML = `${icono.pantalla}${activa ? "Dejar de compartir" : "Compartir pantalla"}`;
    $("#btn-pantalla").classList.toggle("pantalla-activa", activa);
  }

  async function enviar(texto, verRespuesta) {
    if (ocupado) return;
    if (!texto && !imagen && !pantalla.isActive()) {
      onNotify("warning", "Escribe tu duda antes de enviar.");
      entrada.focus();
      return;
    }
    const mensaje = texto || "Ayúdame con lo que se ve aquí.";
    const adjunta = imagen;
    ocupado = true;
    imagen = null;
    entrada.value = "";
    pintarAdjunto();
    mensajes.push({ rol: "estudiante", texto: mensaje, imagen: adjunta });
    pintar();
    try {
      const captura = adjunta || (pantalla.isActive() ? await pantalla.capture() : null);
      const res = await sendChat(getState().session.session_id, {
        message: mensaje,
        reveal_answer: verRespuesta,
        image: captura,
      });
      mensajes.push({ rol: "tutor", texto: res.reply, ejercicio: Boolean(res.exercise) });
      if (res.exercise) setState({ activeExercise: res.exercise, lastAttempt: null, lastHint: null });
    } catch (err) {
      mensajes.pop();
      imagen = adjunta;
      entrada.value = texto;
      pintarAdjunto();
      onError(err);
    } finally {
      ocupado = false;
      pintar();
      entrada.focus();
    }
  }

  $("#redactor").addEventListener("submit", (e) => {
    e.preventDefault();
    enviar(entrada.value.trim(), false);
  });
  entrada.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      enviar(entrada.value.trim(), false);
    }
  });
  entrada.addEventListener("paste", async (e) => {
    const archivo = [...e.clipboardData.files].find((f) => f.type.startsWith("image/"));
    if (!archivo) return;
    e.preventDefault();
    imagen = await leerImagen(archivo);
    pintarAdjunto();
  });
  $("#btn-respuesta").addEventListener("click", () => enviar(entrada.value.trim() || "Muéstrame la respuesta, por favor.", true));
  $("#btn-imagen").addEventListener("click", () => $("#archivo").click());
  $("#archivo").addEventListener("change", async () => {
    const archivo = $("#archivo").files[0];
    $("#archivo").value = "";
    if (!archivo) return;
    try {
      imagen = await leerImagen(archivo);
      pintarAdjunto();
      entrada.focus();
    } catch {
      onNotify("error", "No se pudo leer esa imagen. Prueba con otra.");
    }
  });
  $("#btn-pantalla").addEventListener("click", async () => {
    if (pantalla.isActive()) return pantalla.stop();
    try {
      await pantalla.start(window);
      onNotify("success", "Compartiendo pantalla. La veré cada vez que me escribas.");
    } catch (err) {
      if (err?.name !== "NotAllowedError") onNotify("error", "Este navegador no permite compartir la pantalla.");
    }
  });
  $("#sugerencias").addEventListener("click", (e) => {
    const s = e.target.closest("[data-texto]");
    if (s) enviar(s.dataset.texto, false);
  });
  $("#conversacion").addEventListener("click", (e) => {
    if (e.target.closest("[data-ir-ejercicio]")) ir("practicar");
  });

  pintar();
  return {
    mostrar: () => entrada.focus(),
    // Conversación guardada de días anteriores
    cargar: (guardados) => {
      if (mensajes.length || !guardados?.length) return;
      mensajes = guardados.map((m) => ({ rol: m.role === "estudiante" ? "estudiante" : "tutor", texto: m.content }));
      pintadas = mensajes.length; // La conversación guardada aparece de una vez
      pintar();
    },
    destruir: () => pantalla.isActive() && pantalla.stop(),
  };
}
