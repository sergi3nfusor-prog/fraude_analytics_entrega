"use strict";
(() => {
  const el = id => document.getElementById(id);
  const root = el("sim");
  const fmt = new Intl.NumberFormat("es-BO", {maximumFractionDigits: 2});
  const money = n => fmt.format(n);
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  let rows = [], columns = [], events = [], cuts = [], first = "", last = "";
  let timer, controller, generation = 0, state = "Sin archivo", elapsed = 0, started = 0;
  let page = 0, snapshot = null;
  const speeds = el("velocidad");
  function status(value) {
    state = value;
    document.dispatchEvent(new CustomEvent("simulacion:reproduccion", {detail: value === "En reproducción"}));
    el("estado").textContent = value;
    el("estado").dataset.estado = value;
    el("inicio").textContent = value === "Finalizada" ? "Finalizada" : value === "En reproducción" ? "Pausar" : events.length || value === "En pausa" ? "Reanudar" : "Iniciar";
    el("inicio").disabled = !rows.length || ["Cargando","Finalizada"].includes(value);
    el("reinicio").disabled = !rows.length;
  }
  function stop() {
    if (state === "En reproducción") elapsed += performance.now() - started;
    ++generation;
    clearTimeout(timer);
    controller?.abort();
  }
  function progress() {
    const ms = elapsed + (state === "En reproducción" ? performance.now() - started : 0);
    el("avance").textContent = "Reproducción · " + Math.floor(ms/1000) + " s · " + events.length + " de " + rows.length;
  }
  async function api(url, body, json = false) {
    controller = new AbortController();
    const headers = {"X-CSRFToken": csrf};
    if (json) headers["Content-Type"] = "application/json";
    const res = await fetch(url, {method:"POST", headers, body, signal:controller.signal});
    if (res.redirected) throw Error("Sesión vencida. Vuelve a iniciar sesión.");
    if (!res.headers.get("Content-Type")?.includes("application/json"))
      throw Error(res.status === 413 ? "El límite del CSV es de 16 MB." : "Solicitud interrumpida. Comprueba la sesión y la conexión.");
    const result = await res.json();
    if (!res.ok) throw Error(result.error || "Error al procesar la solicitud.");
    return result;
  }
  function fail(err) {
    stop(); status("Error");
    el("info").textContent = err instanceof TypeError ? "Conexión interrumpida. Reanuda para reintentar el mismo evento." : err.message;
    progress();
  }
  function tableReset() { page = 0; snapshot = null; }
  function period() { el("desde").value = first; el("hasta").value = last; tableReset(); }
  el("archivo").onchange = async () => {
    const file = el("archivo").files[0];
    if (!file) return;
    stop();
    const gen = generation;
    rows = []; events = []; first = last = ""; cuts = []; elapsed = 0;
    period(); status("Cargando"); el("info").textContent = ""; render();
    const form = new FormData(); form.append("archivo", file);
    try {
      const result = await api(root.dataset.upload, form);
      if (gen !== generation) return;
      rows = result.filas; columns = result.columnas;
      if (rows.length) {
        const date = columns.indexOf("Timestamp"), amount = columns.indexOf("Transaction_Amount");
        first = rows[0][date].slice(0,10); last = rows.at(-1)[date].slice(0,10);
        const amounts = rows.map(row => Number(row[amount].trim().replace(",", "."))).sort((a,b)=>a-b);
        cuts = [1,2,3,4].map(q => amounts[Math.ceil(q*amounts.length/5)-1]);
      }
      period(); status(rows.length ? "Lista" : "Sin filas válidas");
      el("info").textContent = rows.length + " válidas · " + result.rechazadas + " rechazadas · " + result.omitidas + " omitidas";
      render();
    } catch (err) { if (gen === generation) fail(err); }
  };
  async function next(gen) {
    if (gen !== generation) return;
    const row = Object.fromEntries(columns.map((key,i)=>[key,rows[events.length][i]]));
    try {
      const event = await api(root.dataset.score, JSON.stringify(row), true);
      if (gen !== generation) return;
      events.push(event);
      if (events.length === rows.length) { stop(); status("Finalizada"); }
      render();
      if (state === "En reproducción") timer = setTimeout(()=>next(gen),Number(speeds.value));
    } catch (err) { if (gen === generation) fail(err); }
  }
  el("inicio").onclick = () => {
    if (state === "En reproducción") { stop(); status("En pausa"); progress(); return; }
    if (state === "Error") el("info").textContent = "";
    started = performance.now(); status("En reproducción"); next(++generation);
  };
  el("reinicio").onclick = () => {
    stop(); events = []; elapsed = 0; tableReset(); status("Lista"); render();
  };
  window.addEventListener("pagehide", () => { stop(); if (rows.length && state === "En reproducción") status("En pausa"); });
  const node = (tag, value) => { const n = document.createElement(tag); n.textContent = value; return n; };
  function bucket(date, unit) {
    return date.slice(0, {Hora:13, Día:10, Mes:7, Año:4}[unit]);
  }
  function previous(key, unit) {
    const date = new Date(key.slice(0,4) + "-" + (key.slice(5,7)||"01") + "-" + (key.slice(8,10)||"01") + "T" + (key.slice(11,13)||"00") + ":00:00Z");
    if (unit === "Año") date.setUTCFullYear(date.getUTCFullYear()-1);
    if (unit === "Mes") date.setUTCMonth(date.getUTCMonth()-1);
    if (unit === "Día") date.setUTCDate(date.getUTCDate()-1);
    if (unit === "Hora") date.setUTCHours(date.getUTCHours()-1);
    return bucket(date.toISOString(),unit);
  }
  function shortLabel(key, unit) {
    if (unit === "Hora") return key.slice(11)+":00";
    if (unit === "Día") return key.slice(8);
    if (unit === "Mes") return ["ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic"][Number(key.slice(5))-1];
    return key;
  }
  function line(counts, unit) {
    const target = el("linea"); target.replaceChildren(); el("detalle").textContent = "";
    const observed = [...counts.keys()];
    el("eje").textContent = "Transacciones por " + unit.toLowerCase() + " · hasta 60 intervalos recientes";
    if (!observed.length) { target.textContent = "Sin actividad en el periodo."; return; }
    const keys = [];
    for (let k = observed.at(-1); k >= observed[0] && keys.length < 60; k = previous(k,unit)) {
      keys.unshift(k); if (k === observed[0]) break;
    }
    const values = keys.map(k=>counts.get(k)||0), peak = Math.max(...values);
    const w = Math.max(270, target.clientWidth), h=188, left=46, right=w-25;
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 "+w+" "+h); svg.setAttribute("aria-label","Transacciones por "+unit.toLowerCase());
    target.append(svg);
    function shape(tag, attrs, value) {
      const n=document.createElementNS(svg.namespaceURI,tag);
      for (const [a,v] of Object.entries(attrs)) n.setAttribute(a,v);
      if (value !== undefined) n.textContent=value;
      svg.append(n); return n;
    }
    const x = i => keys.length===1 ? (left+right)/2 : left+(right-left)*i/(keys.length-1);
    const y = v => 150-128*v/peak;
    for (const v of new Set([0,Math.round(peak/2),peak])) {
      shape("line",{x1:left,x2:right,y1:y(v),y2:y(v),stroke:"#d4dfd9"});
      shape("text",{x:left-8,y:y(v)+4,"text-anchor":"end"},fmt.format(v));
    }
    const pts=values.map((v,i)=>x(i)+","+y(v)).join(" ");
    shape("polygon",{points:x(0)+",150 "+pts+" "+x(keys.length-1)+",150",fill:"#e2eee8"});
    shape("polyline",{points:pts,fill:"none",stroke:"#3a6b5c","stroke-width":2.5});
    const step=Math.ceil(keys.length/Math.max(2,Math.floor((right-left)/65)));
    keys.forEach((k,i)=>{
      const c=shape("circle",{cx:x(i),cy:y(values[i]),r:keys.length<20?4:2.5,fill:"#1e5f74",tabindex:"0"});
      const label=k.replace("T"," ") + (unit==="Hora"?":00":"") + " · "+values[i]+" transacciones";
      c.setAttribute("aria-label",label); c.onfocus=c.onpointerenter=c.onclick=()=>el("detalle").textContent=label;
      if(i%step===0) shape("text",{x:x(i),y:177,"text-anchor":"middle"},shortLabel(k,unit));
    });
    el("detalle").textContent=keys[0].replace("T"," ")+" — "+keys.at(-1).replace("T"," ");
  }
  function bar(target, label, segments, text, detail) {
    const row=node("div",""); row.className="sim-bar"; row.title=detail;
    const track=node("span",""); track.className="track";
    for (const [width,color] of segments) {
      const segment=node("i",""); segment.style.width=width+"%"; segment.style.background=color; track.append(segment);
    }
    row.append(node("span",label),track,node("b",text)); row.setAttribute("aria-label",detail); target.append(row);
  }
  function table(filtered) {
    const cap = Number(el("limite").value)||Infinity;
    const source = snapshot || filtered, total=Math.min(source.length,cap);
    const pages=Math.max(1,Math.ceil(total/25));
    page=Math.min(page,pages-1);
    const body=el("filas");body.replaceChildren();
    for(let i=page*25;i<Math.min(total,(page+1)*25);i++){
      const t=source[source.length-1-i], tr=node("tr","");
      for(const v of [t.fecha.replace("T"," "),t.id,t.usuario||"—",money(t.monto),t.tipo,fmt.format(t.score*100)+" %",t.alerta?"Posible fraude":"Sin alerta"])
        tr.append(node("td",v));
      if(t.alerta) tr.lastChild.className="sospechosa";
      body.append(tr);
    }
    if (!total) {const tr=node("tr",""),td=node("td","Sin transacciones en el periodo.");td.colSpan=7;tr.append(td);body.append(tr);}
    el("pagina").textContent=(page+1)+" / "+pages+(snapshot && state==="En reproducción" ? " · vista fija" : "");
    el("anterior").disabled=page===0;el("siguiente").disabled=page+1>=pages;
  }
  function selected() {
    const from=el("desde").value,to=el("hasta").value;
    return events.filter(t=>(!from || t.fecha.slice(0,10)>=from) && (!to || t.fecha.slice(0,10)<=to));
  }
  function render() {
    const data=selected(),unit=el("unidad").value,counts=new Map(),users=new Map();
    const bands=Array.from({length:5},()=>({n:0,avg:0}));
    let alerts=0,min=Infinity,max=-Infinity;
    for(const t of data){
      alerts+=Number(t.alerta); const key=bucket(t.fecha,unit); counts.set(key,(counts.get(key)||0)+1);
      if(t.usuario){const u=users.get(t.usuario)||{n:0,a:0};u.n++;u.a+=Number(t.alerta);users.set(t.usuario,u);}
      const index=cuts.findIndex(c=>t.monto<=c), b=bands[index<0?4:index];
      b.n++;b.avg+=(t.monto-b.avg)/b.n; min=Math.min(t.monto,min);max=Math.max(t.monto,max);
    }
    el("evaluadas").textContent=fmt.format(data.length);el("alertas").textContent=fmt.format(alerts);
    el("tasa").textContent=(data.length?fmt.format(100*alerts/data.length):"0")+" %";
    line(counts,unit);
    const ranking=[...users].sort((a,b)=>b[1].n-a[1].n||a[0].localeCompare(b[0])).slice(0,10);
    const ut=el("usuarios");ut.replaceChildren();
    for(const [name,u] of ranking){
      const scale=100/ranking[0][1].n;
      bar(ut,name,[[(u.n-u.a)*scale,"#3a6b5c"],[u.a*scale,"#b45309"]],u.n,name+" · "+(u.n-u.a)+" sin alerta · "+u.a+" posibles fraudes");
    }
    if(!ranking.length) ut.textContent=data.length?"Sin User_ID en las transacciones visibles.":"Sin transacciones en el periodo.";
    const mt=el("montos");mt.replaceChildren();
    const top=Math.max(...bands.map(b=>b.avg));
    ["Muy alto","Alto","Medio","Bajo","Muy bajo"].forEach((name,i)=>{
      const b=bands[4-i];bar(mt,name,[[top?100*b.avg/top:0,"#1e5f74"]],b.n?money(b.avg):"—",name+" · "+b.n+" transacciones");
    });
    el("minimo").textContent=data.length?money(min):"—";el("maximo").textContent=data.length?money(max):"—";
    table(data); progress();
  }
  for(const id of ["desde","hasta"]) el(id).onchange=()=>{
    if(el("desde").value && el("hasta").value && el("desde").value>el("hasta").value)
      el(id==="desde"?"hasta":"desde").value=el(id).value;
    tableReset();render();
  };
  el("todo").onclick=()=>{period();render();};
  el("unidad").onchange=render;
  el("limite").onchange=()=>{tableReset();table(selected());};
  el("siguiente").onclick=()=>{if(!snapshot)snapshot=selected();page++;table(snapshot);};
  el("anterior").onclick=()=>{page--;if(page===0)snapshot=null;table(selected());};
  window.addEventListener("resize",render);
  render();
})();
