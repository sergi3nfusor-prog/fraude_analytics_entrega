(() => {
  const fmt = new Intl.NumberFormat("de-DE", {maximumFractionDigits:2});
  const numero = n => fmt.format(n);
  const verde = "#3a6b5c", rojo = "#b83a2d", azul = "#1e5f74";
  const dispositivos = new Map([["Laptop",azul],["Mobile",verde],["Tablet","#a86c28"]]);
  const otros = ["#806993","#706650","#638492"];
  const niveles = ["#cbdcd0",verde,"#d99b3b","#ac5309"];
  function elemento(tag, clase, texto) {
    const e = document.createElement(tag);
    if (clase) e.className = clase;
    if (texto !== undefined) e.textContent = texto;
    return e;
  }
  function svg(tag, attrs, texto) {
    const e = document.createElementNS("http://www.w3.org/2000/svg",tag);
    for (const [k,v] of Object.entries(attrs)) e.setAttribute(k,v);
    if (texto !== undefined) e.textContent=texto;
    return e;
  }
  function leyenda() { return elemento("div","rep-leyenda"); }
  function clave(lista, texto, color) {
    const item=elemento("span"), muestra=elemento("i","rep-clave");
    muestra.style.backgroundColor=color;
    item.append(muestra,document.createTextNode(texto)); lista.append(item);
  }
  function nota(lista, etiqueta, valor) {
    lista.append(elemento("dt","",etiqueta),elemento("dd","",valor));
  }
  function resaltar(e, texto) {
    e.setAttribute("tabindex","0"); e.setAttribute("aria-label",texto);
    e.append(svg("title",{},texto));
  }
  function columnas(area, lista, g) {
    const mensual=Array.isArray(g.tasas), maximo=Math.max(...g.data);
    const resalta=mensual && g.data.length>1 && maximo>0 && g.data.some(v=>v<maximo);
    const ley=leyenda();
    clave(ley,mensual?"Alertas":"Etiquetas positivas (%)",verde);
    if (resalta) clave(ley,"Mayor volumen de alertas",rojo);
    if (mensual) clave(ley,"Línea · tasa de alertas (%)",azul);
    area.append(ley);
    const ancho=Math.max(400,g.labels.length*66+110), alto=202;
    const izquierda=49, derecha=ancho-(mensual?48:12), base=168, techo=22;
    const escala=mensual?Math.max(4,Math.ceil(maximo/4)*4):100;
    const escalaTasa=mensual?Math.max(4,Math.ceil(Math.max(...g.tasas)/4)*4):100;
    const dibujo=svg("svg",{class:"rep-svg",viewBox:"0 0 "+ancho+" "+alto,role:"img","aria-label":g.title});
    if(g.labels.length>6) dibujo.style.setProperty("--ancho-series",ancho+"px");
    for(let i=0;i<=4;i++){
      const y=base-(base-techo)*i/4;
      dibujo.append(svg("line",{x1:izquierda,x2:derecha,y1:y,y2:y,stroke:"#d5dfd8"}),
        svg("text",{x:izquierda-6,y:y+4,"text-anchor":"end"},numero(escala*i/4)+(mensual?"":"%")));
      if(mensual) dibujo.append(svg("text",{x:derecha+5,y:y+4},numero(escalaTasa*i/4)+"%"));
    }
    const paso=(derecha-izquierda)/g.labels.length, puntos=[];
    g.labels.forEach((label,i)=>{
      const v=g.data[i],altoBarra=(base-techo)*v/escala,x=izquierda+paso*(i+.5);
      const color=resalta && v===maximo?rojo:!mensual && v===100?"#ae570d":verde;
      const barra=svg("rect",{x:x-paso*.28,y:base-altoBarra,width:paso*.56,height:altoBarra,rx:2,fill:color});
      const valor=numero(v)+(mensual?"":" %");
      const info=mensual?valor+" alertas / "+numero(g.evaluadas[i])+" evaluadas · "+numero(g.tasas[i])+" %":valor;
      resaltar(barra,label+" · "+info); nota(lista,label,info);
      dibujo.append(barra,svg("text",{x,y:base-altoBarra-5,"text-anchor":"middle"},valor),
        svg("text",{x,y:base+21,"text-anchor":"middle"},label));
      if(mensual) puntos.push([x,base-(base-techo)*g.tasas[i]/escalaTasa]);
    });
    if(mensual){
      dibujo.append(svg("polyline",{points:puntos.map(p=>p.join(",")).join(" "),fill:"none",stroke:azul,"stroke-width":2.4}));
      puntos.forEach(([cx,cy],i)=>{
        const p=svg("circle",{cx,cy,r:4,fill:azul,stroke:"#fff","stroke-width":1});
        resaltar(p,g.labels[i]+" · "+numero(g.tasas[i])+" %");dibujo.append(p);
      });
    }
    area.append(dibujo);
  }
  function dona(area,lista,g) {
    const total=g.data.reduce((s,v)=>s+v,0), stops=[], ley=leyenda();
    const caja=elemento("div","rep-dona"), anillo=elemento("div","rep-anillo");
    let angulo=0;
    g.labels.forEach((l,i)=>{
      const inicio=angulo; angulo+=total?360*g.data[i]/total:0;
      stops.push(niveles[i]+" "+inicio+"deg "+angulo+"deg");
      clave(ley,l+" · "+numero(g.data[i]),niveles[i]); nota(lista,l,numero(g.data[i]));
    });
    anillo.style.background=total?"conic-gradient("+stops.join(",")+")":"#dde5df";
    const centro=elemento("div","rep-centro");
    centro.append(elemento("b","",numero(total)),document.createTextNode("transacciones"));
    anillo.append(centro); caja.append(anillo,ley);area.append(caja);
  }
  function apilado(area,lista,g) {
    const max=Math.max(...g.data),ley=leyenda();
    const colores=g.series.map(s=>{
      if(dispositivos.has(s.label)) return dispositivos.get(s.label);
      const hash=Array.from(s.label).reduce((n,c)=>n+c.codePointAt(0),0);
      return otros[hash%otros.length];
    });
    g.series.forEach((s,j)=>clave(ley,s.label,colores[j]));area.append(ley);
    g.labels.forEach((l,i)=>{
      const fila=elemento("div","rep-fila"), pista=elemento("span","rep-pista"), valores=[];
      g.series.forEach((s,j)=>{
        const n=s.data[i], detalle=s.label+": "+numero(n)+" ("+numero(g.data[i]?100*n/g.data[i]:0)+" %)";
        valores.push(detalle);
        if(!n)return;
        const seg=elemento("i");seg.style.width=100*n/max+"%";seg.style.backgroundColor=colores[j];
        seg.title=detalle;seg.tabIndex=0;seg.setAttribute("aria-label",detalle);pista.append(seg);
      });
      fila.append(elemento("span","",l),pista,elemento("b","",numero(g.data[i])));area.append(fila);
      nota(lista,l,numero(g.data[i])+" alertas · "+valores.join(" · "));
    });
  }
  window.graficoReporte = (g,i) => {
    const caja=document.querySelectorAll(".graficos .grafico")[i], area=caja.querySelector(".lienzo");
    const lista=caja.querySelector("dl"); area.replaceChildren();lista.replaceChildren();
    caja.querySelector("h2").textContent=g.title;
    if(!g.data.length){area.textContent="Sin datos para la selección.";return;}
    if(g.type==="doughnut") dona(area,lista,g);
    else if(g.series) apilado(area,lista,g);
    else columnas(area,lista,g);
  };
})();
