// Shared by the WB panel and the Home Assistant card. Backend contract: list(), change(request).
function scenarioEditor(api) {
  function node(tag, text) {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    return n;
  }
  function button(label, fn) {
    const n = node('button', label);
    n.type = 'button';
    n.onclick = fn;
    return n;
  }
  const host = node('section');
  const shadow = host.attachShadow({mode:'open'});
  const style = node('style', `
    :host{display:block;color:inherit;font:inherit;margin-block:0 1.25rem}
    *{box-sizing:border-box} h2,h3,p{margin:0} h2{font-size:1.2em} h3{font-size:1em}
    .bar,.tools,.row{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}
    .bar,.row{justify-content:space-between} .tools{justify-content:flex-end}
    .stack{display:grid;gap:.8rem} .row,fieldset{padding:.75rem;border:1px solid currentColor;border-color:color-mix(in srgb,currentColor 22%,transparent);border-radius:.7rem;min-width:0}
    fieldset{margin:0} li{margin:.5rem 0} ul{margin:.35rem 0;padding-inline-start:1.3rem}
    button,select,input{font:inherit;color:inherit;background:var(--card-background-color,transparent);border:1px solid currentColor;border-radius:.5rem;padding:.4rem .65rem;min-height:44px;max-width:100%}
    button{cursor:pointer} button:disabled{opacity:.45} option{color:CanvasText;background:Canvas}
    input[type=text]{width:100%} input[type=number]{width:7em} .status{font-size:.92em} .status:empty{display:none}
    label{display:grid;gap:.25rem} .block{display:flex;gap:.4rem;align-items:center;flex-wrap:wrap;margin:.45rem 0}
    select{min-width:0;max-width:100%} @media(max-width:500px){.block select:first-child{width:100%}.tools{justify-content:flex-start}}
  `);
  const body = node('div'); body.className = 'stack';
  const status = node('p'); status.className='status'; status.setAttribute('role','status');
  shadow.append(style, body, status);
  let items = [], channels = {}, editable = true, busy = false;

  async function task(work) {
    if (busy) return;
    busy = true;
    body.inert = true;
    status.textContent = '';
    try { await work(); }
    catch (error) { status.textContent = error.message || 'Ошибка связи'; }
    finally { busy = false; body.inert = false; }
  }
  async function load() {
    const result = await api.list();
    items = result.items; channels = result.channels; editable = result.editable !== false;
    list();
  }
  function list() {
    const bar=node('div'); bar.className='bar';
    bar.append(node('h2','Мои сценарии'));
    if(editable) bar.append(button('Создать сценарий',()=>edit({name:'',conditions:[],actions:[]})));
    body.replaceChildren(bar);
    if (!items.length) body.append(node('p','Сохранённых сценариев пока нет.'));
    for (const item of items) {
      const row=node('div'); row.className='row';
      const desc=node('details');
      desc.append(node('summary',item.name));
      const steps=node('ul');
      for (const group of ['conditions','actions']) for (const s of item[group]) {
        const c=channels[s.channel];
        steps.append(node('li',(group==='conditions'?'Если · ':'')+(c?.title || s.channel)+' · '+(c?.options?.[s.value] ?? s.value)));
      }
      desc.append(steps);
      const tools=node('div'); tools.className='tools';
      if(editable) tools.append(button('Изменить',()=>edit(JSON.parse(JSON.stringify(item)))));
      tools.append(button('Запустить',()=>task(async()=>{status.textContent=(await api.change({op:'run',id:item.id,rev:item.rev})).message;})));
      row.append(desc,tools); body.append(row);
    }
  }
  function edit(draft) {
    status.textContent='';
    const title=node('label','Название');
    const input=node('input'); input.type='text'; input.maxLength=80; input.value=draft.name;
    input.oninput=()=>{draft.name=input.value;}; title.append(input); body.replaceChildren(title);
    for(const [group,caption,access] of [['conditions','Условия запуска','read'],['actions','Действия по порядку','write']]) {
      const box=node('fieldset'); box.append(node('legend',caption)); body.append(box);
      const valid=Object.entries(channels).filter(([,c])=>c[access]);
      const rows=node('div'); box.append(rows);
      const add=button(group==='actions'?'Добавить действие':'Добавить условие',()=>{
        const [key,c]=valid[0];
        draft[group].push({channel:key,value:firstValue(c)});
        draw();
      });
      box.append(add);
      function firstValue(c){return c.options?Object.keys(c.options)[0]:c.min;}
      function draw() {
        rows.replaceChildren();
        const blocks=draft[group];
        add.disabled=!valid.length || blocks.length>=24;
        blocks.forEach((s,i)=>{
          const row=node('div'); row.className='block';
          const channel=node('select'); channel.setAttribute('aria-label',caption+' · канал '+(i+1));
          const option=(value,label)=>{const n=node('option',label);n.value=value;return n;};
          for(const [key,c] of valid) channel.append(option(key,c.title));
          if(!valid.some(([key])=>key===s.channel)) channel.append(option(s.channel,'Недоступен · '+s.channel));
          channel.value=s.channel;
          channel.onchange=()=>{s.channel=channel.value;s.value=firstValue(channels[s.channel]);draw();};
          row.append(channel);
          const c=channels[s.channel];
          if (c) {
            let field;
            if(c.options){
              field=node('select');
              for(const [value,label] of Object.entries(c.options))field.append(option(value,label));
              field.value=s.value;field.onchange=()=>{s.value=field.value;};
            }else{
              field=node('input');field.type='number';field.min=c.min;field.max=c.max;field.step=c.step;field.value=s.value;
              field.oninput=()=>{s.value=field.value===''?null:Number(field.value);};
            }
            field.setAttribute('aria-label',caption+' · значение '+(i+1));row.append(field);
          }
          if(group==='actions') for (const [offset,label] of [[-1,'Выше'],[1,'Ниже']]){
            const j=i+offset;
            const move=button(label,()=>{[blocks[i],blocks[j]]=[blocks[j],blocks[i]];draw();});
            move.disabled=j<0 || j>=blocks.length;row.append(move);
          }
          row.append(button('Убрать',()=>{blocks.splice(i,1);draw();}));rows.append(row);
        });
      }
      draw();
    }
    const tools=node('div');tools.className='tools';
    tools.append(button('Отмена',()=>{status.textContent='';list();}),button('Сохранить',()=>task(async()=>{
      const scene={name:draft.name.trim(),conditions:draft.conditions,actions:draft.actions};
      if (!scene.name || !scene.actions.length) throw Error('Введите название и добавьте хотя бы одно действие');
      await api.change({op:'save',id:draft.id || null,rev:draft.rev || 0,scene});
      await load();status.textContent='Сценарий сохранён';
    })));
    if(draft.id) tools.append(button('Удалить сценарий',()=>{
      const line=node('div');line.className='tools';
      line.append(node('span','Удалить «'+draft.name+'»?'),button('Отмена',()=>edit(draft)),button('Удалить',()=>task(async()=>{
        await api.change({op:'delete',id:draft.id,rev:draft.rev});await load();status.textContent='Сценарий удалён';
      }))); tools.replaceChildren(line);
    }));
    body.append(tools);
  }
  const retry=button('Обновить список',()=>task(load)); shadow.append(retry);
  // Refresh only outside the editor: a refresh there would discard unsaved changes.
  retry.onclick=()=>{if(!body.querySelector('fieldset') || window.confirm('Сбросить правки и загрузить список?')) task(load);};
  task(load);
  return host;
}
