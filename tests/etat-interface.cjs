'use strict';
// Exécute la logique de la page avec un DOM simulé. Ne remplace pas un navigateur réel.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const code=html.split('<script>')[1].split('</script>')[0];
class Element {
 constructor(id){this.id=id;this.style={};this.hidden=false;this.disabled=false;this.value='';this.attrs={};this.children=[];this._text='';this._html='';this.listeners={};this.set=new Set();this.classList={add:x=>this.set.add(x),remove:x=>this.set.delete(x),toggle:(x,v)=>{if(v===undefined)v=!this.set.has(x);v?this.set.add(x):this.set.delete(x);return v;}};}
 setAttribute(k,v){this.attrs[k]=String(v)}
 getAttribute(k){return this.attrs[k]}
 append(e){this.children.push(e)}
 replaceChildren(...e){this.children=e;this._text='';this._html=''}
 set textContent(t){this._text=String(t)} get textContent(){return this._text}
 set innerHTML(t){this._html=String(t);this.children=[];if(this.id==='qContainer'){opts=Array.from({length:4},(_,i)=>new Element('opt'+i))}}
 get innerHTML(){return this._html}
 addEventListener(k,v){this.listeners[k]=v}
 focus(){document.activeElement=this}
 select(){this.selected=true}
 getBoundingClientRect(){return {height:660}}
}
const ids={}; let opts=[];
const document={getElementById:id=>ids[id]??(ids[id]=new Element(id)),querySelectorAll:s=>s==='.screen'?['s0','s1','s2'].map(id=>document.getElementById(id)):s==='.opt'?opts:[],querySelector:s=>document.getElementById(s),createElementNS:(ns,tag)=>new Element(tag),referrer:'https://test-parent.example/integration'};
const sent=[],parent={postMessage:(data,target)=>sent.push({data,target})};
const window={parent,scrollTo(){},addEventListener(){}};
const context=vm.createContext({document,window,navigator:{},URL,requestAnimationFrame:fn=>fn(),ResizeObserver:class{observe(){}},console});
vm.runInContext(code,context);
const run=s=>vm.runInContext(s,context);
const el=id=>document.getElementById(id);
const tests=[];
function test(name,fn){fn();tests.push({name,status:'PASS'})}
test('Aucun prénom requis; focus sur question; validation avant suite',()=>{
 run('startDiag()');assert(el('s1').set.has('active'));assert(el('btnNext').disabled);assert(el('btnBack').disabled);assert.equal(document.activeElement.id,'questionText');
 run('nextQ()');assert.equal(run('current'),0);run('selectOpt(9)');assert.equal(run('answers[0]'),null);
});
test('Précédent puis correction; choix mémorisé',()=>{
 run('selectOpt(0);nextQ();prevQ()');assert.equal(run('answers[0]'),0);assert(el('qContainer').innerHTML.includes('aria-pressed="true"'));run('selectOpt(1)');assert.equal(opts[1].getAttribute('aria-pressed'),'true');run('nextQ()');
});
test('Résultat mixte et radar natif unique',()=>{
 run('answers=[0,0,1,1,3,3,0,0,0,0];buildResults()');assert(el('s2').set.has('active'));assert(el('profilBanner').innerHTML.includes('80/100'));assert(el('profilBanner').innerHTML.includes('Énergie & Récupération'));assert.equal(el('radarChart').children.length,1);assert.equal(el('radarChart').children[0].id,'svg');assert.equal(el('radarChart').children[0].children.filter(x=>x.id==='circle').length,5);
});
test('Redémarrage purge toutes les données et le radar',()=>{
 run("prenom='Alex';restartDiag()");assert(el('s0').set.has('active'));assert.equal(run('prenom'),'');assert.equal(run('answers.every(v=>v===null)'),true);assert.equal(el('radarChart').children.length,0);assert.equal(el('profilBanner').innerHTML,'');assert.equal(el('qContainer').innerHTML,'');assert.equal(el('shareStatus').textContent,'');assert.equal(el('qCount').textContent,'1 / 10');
});
test('Parcours complet répété : toutes les valeurs maximales',()=>{
 run('startDiag();for(let i=0;i<10;i++){selectOpt(0);nextQ()}');assert(el('s2').set.has('active'));assert.equal(el('radarChart').children.length,1);assert.equal((el('scoresGrid').innerHTML.match(/100\/100/g)||[]).length,5);assert(el('profilBanner').innerHTML.includes('même score'));
});
test('Égalité partielle : les deux plus basses traitées',()=>{
 run('answers=[2,2,2,2,1,1,0,0,1,1];buildResults()');assert(el('profilBanner').innerHTML.includes('à égalité'));assert.equal((el('reflections').innerHTML.match(/Priorité de réflexion à explorer/g)||[]).length,2);
});
test('Panne radar simulée : résultats textuels disponibles',()=>{
 run("originalRadar=buildRadar;buildRadar=()=>{throw Error('panne simulée')};buildResults()");assert.equal(el('radarFallback').hidden,false);assert(el('scoresGrid').innerHTML.includes('score-val'));assert(el('reflections').innerHTML.includes('Énergie'));
 run('buildRadar=originalRadar;restartDiag();startDiag();for(let i=0;i<10;i++){selectOpt(3);nextQ()}');assert.equal(el('radarFallback').hidden,true);assert.equal(el('radarChart').children.length,1);
});
test('CTA identiques quels que soient les scores; achat non promis',()=>{
 const first=el('ctaSection').innerHTML;
 run('answers=Array(10).fill(0);buildResults()');assert.equal(el('ctaSection').innerHTML,first);assert(first.includes('37 €'));assert(first.includes('à confirmer'));assert(!first.includes('email='));
});
test('Iframe : message ciblé, hauteur uniquement',()=>{
 assert(sent.length>0);for(const s of sent){assert.equal(s.target,'https://test-parent.example');assert.equal(Object.keys(s.data).join(','),'height');assert.equal(s.data.height,700)}
});
test('Aucun client réseau / stockage ni ressource distante dans le code',()=>{
 assert(!/<script[^>]+src=/.test(html));assert(!/<link[^>]+href=["']https:\/\/fonts/.test(html));assert(!/\b(fetch|XMLHttpRequest|sendBeacon|localStorage|sessionStorage|document\.cookie)\b/.test(code));assert(!/postMessage\([^;]+,\s*['"]\*['"]/.test(code));
});
(async()=>{await run('shareDiagnostic()');assert(!el('shareLink').hidden);assert.equal(el('shareLink').value,'https://casim1106-commits.github.io/diagnostic-panda/');tests.push({name:'Partage de l’URL publique uniquement (fallback simulé)',status:'PASS'});console.log(JSON.stringify({tests,limite:'DOM simulé, sans moteur de rendu ni validation du CSS'},null,2))})().catch(e=>{console.error(e);process.exit(1)});
