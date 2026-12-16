'use strict';
// DOM simulé : assertions sur le parcours et les données, pas de test CSS.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const code=html.split('<script>')[1].split('</script>')[0];
let opts=[],calls=[],events=[],sent=[];
class Element {
 constructor(id){this.id=id;this.style={};this.hidden=false;this.disabled=false;this.checked=false;this.value='';this.attrs={};this.children=[];this._text='';this._html='';this.listeners={};this.set=new Set();this.classList={add:x=>this.set.add(x),remove:x=>this.set.delete(x),toggle:(x,v)=>{if(v===undefined)v=!this.set.has(x);v?this.set.add(x):this.set.delete(x);return v;}}}
 setAttribute(k,v){this.attrs[k]=String(v)} getAttribute(k){return this.attrs[k]} removeAttribute(k){delete this.attrs[k];delete this[k]}
 append(e){this.children.push(e)} replaceChildren(...e){this.children=e;this._text='';this._html=''}
 set textContent(t){this._text=String(t)} get textContent(){return this._text}
 set innerHTML(t){this._html=String(t);this.children=[];if(this.id==='qContainer'){opts=Array.from({length:4},(_,i)=>new Element('opt'+i))}}
 get innerHTML(){return this._html} addEventListener(k,v){this.listeners[k]=v} focus(){document.activeElement=this}
 select(){this.selected=true} getBoundingClientRect(){return {height:660}}
}
const ids={};const document={getElementById:id=>ids[id]??(ids[id]=new Element(id)),querySelectorAll:s=>s==='.screen'?['s0','s1','s2'].map(id=>document.getElementById(id)):s==='.opt'?opts:[],querySelector:s=>document.getElementById(s),createElementNS:(ns,tag)=>new Element(tag),createElement:tag=>new Element(tag),referrer:'https://test-parent.example/integration'};
const el=id=>document.getElementById(id);el('requestCodeBtn').disabled=false;
const config={enabled:true,mode:'demo',marketing:true,public_url:'https://diagnostic.example.test/',masterclass_url:'https://example.test/masterclass',cockpit_url:'',privacy_url:'https://example.test/privacy',parent_origin:'https://test-parent.example'};
const window={parent:{postMessage:(data,target)=>sent.push({data,target})},location:{protocol:'http:'},scrollTo(){},addEventListener(){}};
let apiError=false;
const fetch=async(path,options)=>{const body=options.body?JSON.parse(options.body):null;calls.push({path,body});
 if(path==='/api/config')return {ok:true,json:async()=>config};
 if(path.endsWith('/request'))return apiError?{ok:false,json:async()=>({error:'Erreur simulée'})}:{ok:true,json:async()=>({challenge:'mock-challenge',demo_code:'123456'})};
 if(path.endsWith('/verify'))return {ok:true,json:async()=>({mode:'demo',pdf:'JVBERg=='})};
 throw Error('unexpected path')
};
const context=vm.createContext({document,window,navigator:{},URL,fetch,Uint8Array,Blob,atob,requestAnimationFrame:fn=>fn(),ResizeObserver:class{observe(){}},console});
vm.runInContext(code,context);const run=s=>vm.runInContext(s,context);const tests=[];
async function check(name,fn){await fn();tests.push({name,status:'PASS'})}
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
await check('Départ sans prénom et navigation bloquée tant que non répondu',()=>{run('startDiag()');assert(el('s1').set.has('active'));assert(el('btnNext').disabled);assert(el('btnBack').disabled);assert.equal(document.activeElement.id,'questionText');run('nextQ()');assert.equal(run('current'),0);assert.equal(calls.length,0);});
await check('Correction et choix mémorisé',()=>{run('selectOpt(0);nextQ();prevQ();selectOpt(2)');assert.equal(run('answers[0]'),2);assert.equal(opts[2].getAttribute('aria-pressed'),'true');});
await check('Résultats et première priorité sans email',async()=>{run("prenom='Alex';answers=[0,0,1,1,3,3,0,0,0,0];buildResults()");await settle();assert.equal(el('overviewAvg').textContent,'80/100');assert.match(el('firstStep').innerHTML,/Énergie & Récupération/);assert(el('s2').set.has('active'));assert.equal(el('radarChart').children.length,1);assert(calls.every(c=>c.body===null));assert.equal(el('emailForm').hidden,false);});
await check('CTA seulement si configurés et URL publique seule',async()=>{assert.equal(el('ctaSection').children.filter(e=>e.id==='a').length,1);assert.equal(el('shareBtn').disabled,false);await run('shareDiagnostic()');assert.equal(el('shareLink').value,'https://diagnostic.example.test/');});
await check('Égalités sans priorité arbitraire',async()=>{run('answers=Array(10).fill(3);buildResults()');await settle();assert.match(el('firstStep').innerHTML,/Choisis une dimension/);run('answers=[2,2,2,2,1,1,0,0,1,1];buildResults()');await settle();assert.match(el('firstStep').innerHTML,/Plusieurs dimensions à égalité/);});
await check('Radar en panne : résultat et plan accessibles',async()=>{run("originalRadar=buildRadar;buildRadar=()=>{throw Error('panne')};buildResults()");await settle();assert.equal(el('radarFallback').hidden,false);assert.match(el('firstStep').innerHTML,/premier pas/);run('buildRadar=originalRadar;buildResults()');await settle();assert.equal(el('radarChart').children.length,1);});
await check('Envoi du code : email et accord seulement, pas les réponses',async()=>{el('reportEmail').value='alex@example.test';el('marketingConsent').checked=false;await el('emailForm').listeners.submit({preventDefault(){}});assert.deepEqual(calls.at(-1).body,{email:'alex@example.test',marketing:false});assert.equal(el('codeForm').hidden,false);assert.match(el('demoCode').textContent,/123456/);});
await check('Échange du code : cinq scores, prénom et jeton seulement',async()=>{el('reportCode').value='123456';await el('codeForm').listeners.submit({preventDefault(){}});const body=calls.at(-1).body;assert.deepEqual(Object.keys(body),['challenge','code','scores','prenom']);assert.equal(Object.keys(body.scores).length,5);assert(!('answers' in body));assert.equal(el('demoDownload').hidden,false);assert.match(el('reportStatus').textContent,/Aucun email réel/);});
await check('Redémarrage purge email, code, résultat et lien de démo',()=>{run('restartDiag()');assert.equal(el('reportEmail').value,'');assert.equal(el('reportCode').value,'');assert.equal(el('demoDownload').hidden,true);assert.equal(run('challengeId'),'');assert.equal(run('answers.every(v=>v===null)'),true);assert.equal(el('radarChart').children.length,0);assert(!run('demoBlobUrl'));});
await check('Échec service : aucun faux succès',async()=>{run('answers=Array(10).fill(0);buildResults()');await settle();el('reportEmail').value='alex@example.test';apiError=true;await el('emailForm').listeners.submit({preventDefault(){}});assert.match(el('reportStatus').textContent,/Erreur simulée/);assert.equal(el('codeForm').hidden,true);});
await check('Iframe : uniquement hauteur vers origine autorisée',()=>{assert(sent.length>0);for(const s of sent){assert.equal(s.target,'https://test-parent.example');assert.deepEqual(Object.keys(s.data),['height'])}});
await check('Aucune API externe / stockage navigateur',()=>{assert(!/\b(XMLHttpRequest|sendBeacon|localStorage|sessionStorage|document\.cookie)\b/.test(code));assert(!/postMessage\([^;]+,\s*['"]\*['"]/.test(code));assert(!/<script[^>]+src=/.test(html))});
console.log(JSON.stringify({tests,limite:'DOM simulé, sans moteur CSS ; service simulé'},null,2))
})().catch(err=>{console.error(err);process.exit(1)});
