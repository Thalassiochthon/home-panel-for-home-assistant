class SmartLogicScenarioCard extends HTMLElement {
  setConfig(config) { this.config=config; }
  set hass(hass) {
    this.home=hass;
    if (this.firstChild) return;
    const card=document.createElement('ha-card');
    const content=document.createElement('div');
    content.style.padding='16px';
    const call=(op,data={})=>this.home.callWS({type:'smartlogic_scenarios/manage',op,...data});
    content.append(scenarioEditor({list:()=>call('list'),change:({op,id,...data})=>call(op,{key:id,...data})}));
    card.append(content);this.append(card);
  }
  getCardSize(){return 4;}
}
customElements.define('smartlogic-scenarios',SmartLogicScenarioCard);
