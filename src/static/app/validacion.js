// Mensajes de los formularios en español, sin importar el idioma del navegador.
function mensaje(campo) {
  const v = campo.validity;
  if (v.valueMissing) return "Completa este campo.";
  if (v.typeMismatch && campo.type === "email") return "Escribe un correo válido, por ejemplo: nombre@gmail.com";
  if (v.tooShort) return `Escribe al menos ${campo.minLength} caracteres (llevas ${campo.value.length}).`;
  if (v.tooLong) return `Escribe como máximo ${campo.maxLength} caracteres.`;
  if (v.patternMismatch) return "Revisa el formato de este campo.";
  return "Revisa este campo.";
}

document.addEventListener(
  "invalid",
  (e) => {
    const campo = e.target;
    campo.setCustomValidity("");
    if (!campo.validity.valid) campo.setCustomValidity(mensaje(campo));
  },
  true
);
document.addEventListener("input", (e) => e.target.setCustomValidity?.(""), true);
