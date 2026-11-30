export function saveCsv(rows,name){
  if(!rows.length)return;
  const fields=Object.keys(rows[0]),quote=v=>v==null?"":`"${String(v).replaceAll('"','""')}"`;
  const text=[fields,...rows.map(r=>fields.map(f=>r[f]))].map(r=>r.map(quote).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob([text],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
