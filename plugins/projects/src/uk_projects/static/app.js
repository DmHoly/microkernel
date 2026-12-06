export async function mount(root,ui){
 root.append(ui.element('h1','Projects'),ui.element('p','Create tasks for your workspace.','muted'));const card=ui.card('Tasks'),list=document.createElement('ul'),form=document.createElement('form'),input=document.createElement('input');input.required=true;input.maxLength=200;input.placeholder='New task';input.setAttribute('aria-label','New task');form.append(input,ui.element('button','Add'));card.append(form,list);root.append(card);
 async function refresh(){list.replaceChildren(...(await ui.api('tasks')).map(t=>ui.element('li',`${t.title} · ${t.status}`)))}
 form.onsubmit=async e=>{e.preventDefault();try{await ui.api('tasks',{method:'POST',body:{title:input.value}});input.value='';await refresh()}catch(e){ui.notify(e.message)}};await refresh();
}
