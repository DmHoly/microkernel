export async function mount(root,ui){
 root.append(ui.element('h1','Data workspace'),ui.element('p','Manage the shared dataset used by reporting and machine learning.','muted'));
 const card=ui.card('Dataset'), area=document.createElement('textarea');area.rows=10;area.style.width='100%';area.setAttribute('aria-label','Dataset as JSON');area.value=JSON.stringify(await ui.api('rows'),null,2);const save=ui.element('button','Save dataset');save.onclick=async()=>{try{await ui.api('rows',{method:'PUT',body:JSON.parse(area.value)});ui.notify('Dataset saved')}catch(e){ui.notify(e.message)}};card.append(area,save);root.append(card);
}
