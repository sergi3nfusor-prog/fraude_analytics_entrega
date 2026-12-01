(() => {
  const formato = new Intl.NumberFormat("es-BO", {maximumFractionDigits: 2});
  const texto = (v) => String(v ?? "—");
  const escapeHtml = (v) => texto(v).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const mostrar = (k,v) => ["monto","puntaje","tasa"].includes(k) && v != null ? formato.format(v) : texto(v);

  // Cuando hay búsqueda local, el CSV conserva la selección de todas las páginas.
  const enlace = document.querySelector("#exportar");
  enlace?.addEventListener("click", (evento) => {
    if (!window.jQuery?.fn.dataTable?.isDataTable("#analyticsTable")) return;
    const tabla = jQuery("#analyticsTable").DataTable();
    if (!tabla.search()) return;
    evento.preventDefault();
    const columnas = tabla.settings()[0].aoColumns
      .filter(col => col.mData !== "accion")
      .map(col => [col.mData, col.nTh.textContent]);
    if (document.body.dataset.dashboard === "alertas") columnas.push(["nota", "Nota"]);
    const filas = tabla.rows({search:"applied"}).data().toArray();
    function campo(valor) {
      let s = String(valor ?? "");
      if (typeof valor === "string" && /^[=+@-]/.test(s.trimStart())) s = "'" + s;
      return '"' + s.replaceAll('"','""') + '"';
    }
    const lineas = [columnas.map(col => col[1]), ...filas.map(fila => columnas.map(col => fila[col[0]]))];
    const contenido = "\ufeff" + lineas.map(linea => linea.map(campo).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob([contenido], {type:"text/csv;charset=utf-8"}));
    const descarga = document.createElement("a");
    descarga.href = url;
    descarga.download = document.body.dataset.dashboard + ".csv";
    descarga.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  window.renderDataTable = (selector, columns, rows) => {
    const tabla = document.querySelector(selector), pie = document.querySelector("#paginador");
    if (window.jQuery?.fn.dataTable?.isDataTable(tabla)) jQuery(tabla).DataTable().destroy();
    tabla.replaceChildren(); pie.replaceChildren();
    const accion = (r) => '<button type="button" data-revision="' + Number(r.id) + '">Revisar</button>';
    function decorarEstado(celda, fila) {
      const etiqueta=document.createElement("span");
      etiqueta.className="estado-alerta";
      etiqueta.dataset.estado=fila.estado_codigo;
      etiqueta.textContent=fila.estado;
      celda.replaceChildren(etiqueta);
    }
    if (window.jQuery?.fn.DataTable) {
      const excel = window.JSZip && jQuery.fn.dataTable.Buttons;
      jQuery(tabla).DataTable({data:rows, order:[], pageLength:10, autoWidth:false, lengthChange:false,
        dom:excel ? "Bfrtip" : "frtip", buttons:excel ? [{extend:"excelHtml5",text:"Excel",
          exportOptions:{columns:columns.map((c,i)=>c.data==="accion"?-1:i).filter(i=>i>=0),
            format:{body:(v)=>{const d=document.createElement("div"); d.innerHTML=v; const s=d.textContent; return /^[=+@-]/.test(s.trim())?"'"+s:s;}}}}] : [],
        columns:columns.map(c=>({title:escapeHtml(c.title),data:c.data,orderable:c.data!=="accion",
          createdCell:c.data==="estado"?((td,v,r)=>decorarEstado(td,r)):undefined,
          render:(v,t,r)=>t==="display" ? (c.data==="accion"?accion(r):escapeHtml(mostrar(c.data,v))) : v??""})),
        language:{search:"Buscar",emptyTable:"Sin resultados",zeroRecords:"Sin coincidencias",
          info:"_START_–_END_ de _TOTAL_",infoEmpty:"0 resultados",infoFiltered:"(de _MAX_)",
          paginate:{previous:"Anterior",next:"Siguiente"}}});
      return;
    }
    const head=tabla.createTHead().insertRow();
    columns.forEach(c=>{const th=document.createElement("th");th.textContent=c.title;head.append(th);});
    const body=tabla.createTBody(); let pagina=0;
    function dibujar(){
      body.replaceChildren(); pie.replaceChildren();
      for(const r of rows.slice(pagina*10,(pagina+1)*10)){
        const tr=body.insertRow();
        columns.forEach(c=>{const td=tr.insertCell(); if(c.data==="accion")td.innerHTML=accion(r);
          else if(c.data==="estado")decorarEstado(td,r);
          else td.textContent=mostrar(c.data,r[c.data]);});
      }
      const paginas=Math.ceil(rows.length/10);
      for(const [etiqueta,paso] of [["Anterior",-1],["Siguiente",1]]){
        const b=document.createElement("button"); b.textContent=etiqueta;
        b.disabled=pagina+paso<0||pagina+paso>=paginas;
        b.onclick=()=>{pagina+=paso;dibujar();};pie.append(b);
        if(paso<0)pie.append(document.createTextNode(paginas?(pagina+1)+" / "+paginas:"Sin resultados"));
      }
    }
    dibujar();
  };
})();
