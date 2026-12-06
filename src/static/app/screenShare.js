// Pantalla compartida: se elige una vez y solo se toma una imagen al enviar un mensaje.

const MAX_PIXELS = 800_000; // Más grande gasta más cuota por mensaje

export function toJpeg(source, width, height, maxPixels = MAX_PIXELS) {
  const scale = Math.min(1, Math.sqrt(maxPixels / (width * height)));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", 0.85);
}

export function createScreenShare(onChange) {
  let stream = null;
  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;

  function stop() {
    stream?.getTracks().forEach((track) => track.stop());
    stream = null;
    video.srcObject = null;
    onChange();
  }

  return {
    video,
    stop,
    isActive: () => stream !== null,

    // `win` es la ventana donde se hizo clic (la página o la ventana flotante).
    async start(win) {
      stream = await win.navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 5 } });
      stream.getVideoTracks()[0].addEventListener("ended", stop);
      video.srcObject = stream;
      onChange();
      video.play().catch(() => {}); // Una pantalla quieta puede tardar en dar su primer cuadro
    },

    // Imagen de lo que se ve ahora mismo.
    async capture() {
      const track = stream.getVideoTracks()[0];
      if ("ImageCapture" in window) {
        // Funciona aunque esta pestaña esté en segundo plano. Si la pantalla no
        // cambia puede no entregar un cuadro nuevo: ahí sirve el último del video.
        const frame = await Promise.race([
          new ImageCapture(track).grabFrame().catch(() => null),
          new Promise((resolve) => setTimeout(() => resolve(null), 1200)),
        ]);
        if (frame) return toJpeg(frame, frame.width, frame.height);
      }
      for (let i = 0; i < 20 && !video.videoWidth; i++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
      if (!video.videoWidth) throw new Error("No pude ver tu pantalla. Vuelve a compartirla.");
      return toJpeg(video, video.videoWidth, video.videoHeight);
    },
  };
}
