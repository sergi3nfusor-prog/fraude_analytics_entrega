(() => {
  const panel=document.querySelector(".panel"), form=document.querySelector("#filtersForm");
  const estadoCarga=document.querySelector("#estadoCarga");
  const selector=document.body.dataset.dashboard;
  const nombres={prueba:"Prueba",entrenamiento:"Entrenamiento",nueva:"Nueva",todas:"Todas",
    pendiente:"Pendiente",en_revision:"En revisión",confirmada:"Alerta confirmada en revisión manual",descartada:"Descartada"};
  const meses=["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"];
  const colores=selector==="alertas" ? ["#b45309","#1e5f74","#ae5438","#568272"] : ["#1e5f74","#3a6b5c","#21695b","#335e70"];
  const formato=new Intl.NumberFormat("es-BO",{maximumFractionDigits:2});
  const graficos=[];
  let filas=[], solicitud;
  const nodo=(tag,txt)=>{const el=document.createElement(tag);el.textContent=txt;return el;};

  async function json(url,config){
    const respuesta=await fetch(url,config);
    if(respuesta.redirected){window.location.assign(respuesta.url);throw new Error("Inicia sesión para continuar.");}
    if(!respuesta.ok){const e=await respuesta.json().catch(()=>({}));throw new Error(e.error||"No se pudo completar la solicitud.");}
    return respuesta.json();
  }
  function pintarKpis(kpis){
    const grid=document.querySelector("#kpiGrid");grid.replaceChildren();
    for(const k of kpis){
      const tarjeta=document.createElement("article");tarjeta.className="kpi "+k.tone;
      tarjeta.append(nodo("h2",k.title),nodo("strong",k.value),nodo("small",k.detail));grid.append(tarjeta);
    }
  }
  function pintarGrafico(g,i){
    if (selector==="reporte") return window.graficoReporte(g,i);
    const canvas=document.querySelector("#chart-"+i), caja=canvas.closest(".grafico");
    caja.querySelector("h2").textContent=g.title;
    const lista=caja.querySelector("dl");lista.replaceChildren();
    const detalle = new Intl.NumberFormat("es-BO",{maximumFractionDigits:4});
    g.labels.forEach((v,j)=>lista.append(nodo("dt",typeof v==="number"?detalle.format(v):v),nodo("dd",detalle.format(g.data[j]))));
    const area=canvas.parentNode;area.querySelectorAll(".respaldo").forEach(el=>el.remove());
    graficos[i]?.destroy(); graficos[i]=null;
    canvas.hidden=!window.Chart||!g.data.length;
    if(canvas.hidden){
      const bloque=document.createElement("div");bloque.className="respaldo";
      if(!g.data.length)bloque.textContent="Sin datos para la selección.";
      else g.labels.forEach((label,j)=>{const linea=document.createElement("div");linea.className="barra";
        const barra=document.createElement("meter");barra.max=Math.max(1,...g.data);barra.value=g.data[j];
        barra.style.setProperty("--color-serie",colores[g.type==="doughnut"?j:i]);
        linea.append(nodo("span",label),barra,nodo("strong",formato.format(g.data[j])));bloque.append(linea);});
      area.append(bloque);area.style.overflowY="auto";return;
    }
    area.style.overflowY="";
    const dona=g.type==="doughnut";
    const puntos=g.eje_x ? g.labels.map((x,j)=>({x,y:g.data[j]})) : g.data;
    const ejes=g.eje_x ? {x:{type:"linear",min:0,max:1,title:{display:true,text:g.eje_x}},
      y:{min:0,max:1,title:{display:true,text:g.eje_y}}} : {y:{beginAtZero:true},x:{grid:{display:false}}};
    if(g.horizontal) {
      ejes.x={beginAtZero:true};
      ejes.y={grid:{display:false},ticks:{autoSkip:false,font:{size:10},
        callback:function(valor){const s=this.getLabelForValue(valor);return s.length>23?s.slice(0,21)+"…":s;}}};
    }
    graficos[i]=new Chart(canvas,{type:g.type,data:{labels:g.labels,datasets:[{data:puntos,
      backgroundColor:dona?colores:colores[i],borderColor:dona?"#fcfdfb":colores[i],borderWidth:dona?2:1,
      borderRadius:g.type==="bar"?4:0,tension:g.eje_x?0:.22,pointRadius:g.eje_x?0:2}]},options:{responsive:true,maintainAspectRatio:false,
      animation:false,indexAxis:g.horizontal?"y":"x",locale:"es-BO",plugins:{legend:{display:dona,position:"bottom"}},
      scales:dona?{}:ejes}});
  }
  async function actualizar(){
    solicitud?.abort();const control=new AbortController();solicitud=control;
    const parametros=new URLSearchParams(new FormData(form));const p=parametros.get("particion");
    document.querySelector("#avisoParticion").hidden=!["entrenamiento","todas"].includes(p);
    document.querySelector("#exportar").href=panel.dataset.export+"?"+parametros;
    estadoCarga.textContent="Actualizando…";panel.setAttribute("aria-busy","true");
    try{
      const d=await json(panel.dataset.api+"?"+parametros,{signal:control.signal});
      if(control.signal.aborted)return;
      pintarKpis(d.kpis);d.charts.forEach(pintarGrafico);filas=d.table.rows;
      window.renderDataTable("#analyticsTable",d.table.columns,filas);
      estadoCarga.textContent="";
    }catch(e){if(e.name!=="AbortError")estadoCarga.textContent=e.message;}
    finally{if(!control.signal.aborted)panel.setAttribute("aria-busy","false");}
  }
  async function iniciar(){
    try{
      const opciones=await json(panel.dataset.opciones);
      const inicio=new URLSearchParams(location.search);
      for(const select of form.querySelectorAll("select")){
        const k=select.name;select.replaceChildren();
        if(k!=="particion")select.add(new Option("Todos","all"));
        for(const v of opciones[k])select.add(new Option(k==="mes"?meses[v-1]:nombres[v]||v,v));
        const valor=inicio.get(k);if([...select.options].some(o=>o.value===valor))select.value=valor;
      }
      await actualizar();
    }catch(e){estadoCarga.textContent=e.message;}
  }
  form.addEventListener("change",actualizar);
  form.addEventListener("submit",e=>{e.preventDefault();actualizar();});
  if(selector==="alertas"){
    const dialogo=document.querySelector("#revision"),editar=document.querySelector("#formRevision");
    document.querySelector("#analyticsTable").addEventListener("click",e=>{
      const btn=e.target.closest("[data-revision]");if(!btn)return;
      const r=filas.find(v=>v.id===Number(btn.dataset.revision));if(!r)return;
      editar.dataset.id=r.id;editar.elements.estado.value=r.estado_codigo;editar.elements.nota.value=r.nota;
      document.querySelector("#idAlerta").textContent=r.transaction_id;
      document.querySelector("#montoAlerta").textContent=r.monto.toLocaleString("es-BO",{minimumFractionDigits:2,maximumFractionDigits:2});
      document.querySelector("#puntajeAlerta").textContent=formato.format(r.puntaje)+" %";
      document.querySelector("#errorRevision").textContent="";dialogo.showModal();
    });
    document.querySelector("#cerrar").onclick=()=>dialogo.close();
    editar.onsubmit=async e=>{e.preventDefault();const guardar=editar.querySelector('[type="submit"]');guardar.disabled=true;
      try{await json(panel.dataset.estado,{method:"POST",headers:{"Content-Type":"application/json",
        "X-CSRFToken":document.querySelector('meta[name="csrf-token"]').content},body:JSON.stringify({
        transaccion_id:editar.dataset.id,estado:editar.elements.estado.value,nota:editar.elements.nota.value})});
        dialogo.close();await actualizar();
      }catch(err){document.querySelector("#errorRevision").textContent=err.message;}
      finally{guardar.disabled=false;}};
  }
  iniciar();
})();
