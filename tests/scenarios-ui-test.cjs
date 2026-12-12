const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class El {
  constructor(tag){this.tag=tag;this.children=[];this.style={};}
  attachShadow(){return this.shadow=new El('shadow');}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  setAttribute(key,val){this[key]=val;}
  get firstChild(){return this.children[0];}
  all(){return [this,...this.children.flatMap(n=>n.all()),...(this.shadow?.all()||[])];}
  querySelector(tag){return this.all().find(n=>n.tag===tag);}
}
let Card;
const ctx={document:{createElement:t=>new El(t)},HTMLElement:El,customElements:{define:(id,c)=>Card=c}};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('modules/scenarios/editor.js','utf8')+fs.readFileSync('integrations/ha-scenarios/card.js','utf8'),ctx);
const card=new Card(), calls=[];
let items=[];
const channels={light:{title:'Свет',read:true,write:true,options:{on:'Вкл.',off:'Выкл.'}},presence:{title:'Движение',read:true,options:{on:'Есть',off:'Нет'}}};
card.hass={callWS:async data=>{
  calls.push(JSON.parse(JSON.stringify(data)));
  if(data.op==='list')return {items,channels};
  if(data.op==='save')items=[{...data.scene,id:'abc',rev:1}];
  if(data.op==='delete')items=[];
  return {message:'Команды отправлены'};
}};
const find=(prop,val)=>{const n=card.all().find(el=>el[prop]===val);assert.ok(n,val);return n;};
const click=label=>find('textContent',label).onclick();
(async()=>{
  await new Promise(resolve=>setImmediate(resolve));
  click('Создать сценарий');
  const title=find('tag','input');title.value='Домой';title.oninput();
  click('Добавить условие');click('Добавить действие');click('Добавить действие');
  const second=find('aria-label','Действия по порядку · значение 2');second.value='off';second.onchange();
  card.all().filter(n=>n.textContent==='Выше')[1].onclick();
  await click('Сохранить');
  assert.deepEqual(calls.find(c=>c.op==='save').scene.actions.map(s=>s.value),['off','on']);
  await click('Запустить');assert.equal(calls.at(-1).key,'abc');assert.ok(!('id' in calls.at(-1)));
  click('Изменить');click('Удалить сценарий');await click('Удалить');assert.equal(items.length,0);
  console.log('Shared editor and HA card: create, reorder, persist, run and delete passed.');
})().catch(err=>{console.error(err);process.exitCode=1;});
