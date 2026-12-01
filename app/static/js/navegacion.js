(() => {
  const menu = document.querySelector("#menu-app");
  const nav = document.querySelector("#nav-app");
  const shade = document.querySelector("#sombra-menu");
  const group = document.querySelector("#grupo-pred");
  const mobile = matchMedia("(max-width:720px)");
  let compact = false, drawer = false;
  try { compact = sessionStorage.getItem("menuCompacto") === "1"; } catch {}
  function update() {
    const open = mobile.matches ? drawer : !compact;
    document.body.classList.toggle("menu-compacto", !mobile.matches && compact);
    document.body.classList.toggle("menu-abierto", mobile.matches && drawer);
    menu.setAttribute("aria-expanded", String(open));
    menu.setAttribute("aria-label", open ? "Plegar menú" : "Abrir menú");
    nav.inert = mobile.matches && !drawer;
    shade.hidden = !mobile.matches || !drawer;
  }
  function saveCompact(value) {
    compact = value;
    try { sessionStorage.setItem("menuCompacto", compact ? "1" : "0"); } catch {}
  }
  function closeDrawer() { drawer = false; update(); menu.focus(); }
  menu.addEventListener("click", () => {
    if (mobile.matches) drawer = !drawer;
    else saveCompact(!compact);
    update();
  });
  group.querySelector("summary").addEventListener("click", event => {
    if (!mobile.matches && compact) {
      event.preventDefault(); saveCompact(false); group.open = true; update();
    }
  });
  shade.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && drawer) closeDrawer();
  });
  document.addEventListener("focusin", event => {
    if (drawer && !nav.contains(event.target) && event.target !== menu) { drawer = false; update(); }
  });
  mobile.addEventListener("change", () => { drawer = false; update(); });
  update();
})();
