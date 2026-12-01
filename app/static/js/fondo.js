(() => {
  const svg = document.getElementById("fondo-reporte");
  const control = document.getElementById("pausa-fondo");
  const reducido = matchMedia("(prefers-reduced-motion: reduce)");
  let preferencia = null;
  let reproduciendo = false;
  try { preferencia = sessionStorage.getItem("fondo-pausado"); } catch {}

  function actualizar() {
    const pausado = reproduciendo || (preferencia === null ? reducido.matches : preferencia === "1");
    if (pausado) svg.pauseAnimations();
    else svg.unpauseAnimations();
    control.disabled = reproduciendo;
    control.textContent = reproduciendo ? "Fondo en pausa durante la reproducción" :
      pausado ? "Reanudar fondo" : "Pausar fondo";
    control.setAttribute("aria-pressed", String(pausado));
  }
  control.addEventListener("click", () => {
    preferencia = svg.animationsPaused() ? "0" : "1";
    try { sessionStorage.setItem("fondo-pausado", preferencia); } catch {}
    actualizar();
  });
  document.addEventListener("simulacion:reproduccion", evento => {
    reproduciendo = evento.detail;
    actualizar();
  });
  reducido.addEventListener("change", actualizar);
  actualizar();
})();
