export async function request(url, options={}) {
  const headers=new Headers(options.headers); headers.set('X-UKernel-Request','1');
  if(options.body && typeof options.body!=='string'){headers.set('Content-Type','application/json');options={...options,body:JSON.stringify(options.body)};}
  const r=await fetch(url,{...options,headers,credentials:'same-origin'});
  if(!r.ok){const err=await r.json().catch(()=>({detail:r.statusText}));throw Error(typeof err.detail==='string'?err.detail:`API ${r.status}`);}
  return r.status===204?null:r.json();
}
export function sdk(id,signal){return {
  api:(path,options={})=>request(`/api/${id}/${path.replace(/^\//,'')}`,{signal,...options}),
  element(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e},
  notify(message){const n=document.querySelector('#toast');n.textContent=message;n.hidden=false;clearTimeout(n.timer);n.timer=setTimeout(()=>n.hidden=true,4000)},
  card(title){const e=document.createElement('section');e.className='card';const h=document.createElement('h2');h.textContent=title;e.append(h);return e},
  signal
}}
