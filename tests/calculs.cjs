'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const code=html.split('<script>')[1].split('let prenom =')[0];
const context=vm.createContext({});
vm.runInContext(code+'\nthis.calculate=calculateScores;this.questions=QUESTIONS;this.axes=AXES;this.classify=classify;',context);
const {calculate,questions,axes,classify}=context;
assert.equal(questions.length,10);
assert.equal(axes.length,5);
for(let i=0;i<5;i++){assert.equal(questions.filter(q=>q.axis===axes[i].id).length,2)}
for(const q of questions) assert.equal(q.opts.map(o=>o.score).join(','),'4,3,2,1');
for(const invalid of [null,[],Array(10),Array(10).fill(null),Array(10).fill(4),Array(10).fill(-1),Array(10).fill('1'),Array(9).fill(0)])assert.equal(calculate(invalid),null);
let allEqual=0, tiedMin=0, weakHighAvg=0, minObserved=100,maxObserved=0;
const input=Array(10).fill(0);
for(let n=0;n<4**10;n++){
  let bits=n;
  for(let i=0;i<10;i++){input[i]=bits%4;bits=Math.floor(bits/4)}
  const r=calculate(input);
  const expected=[];
  for(let i=0;i<5;i++)expected.push(Math.round(((4-input[2*i])+(4-input[2*i+1]))/8*100));
  const actual=axes.map(a=>r.scores[a.id]);
  assert.equal(actual.join(','),expected.join(','));
  const mean=Math.round(expected.reduce((a,b)=>a+b,0)/5);
  assert.equal(r.avg,mean);
  const min=Math.min(...expected),max=Math.max(...expected);
  assert.equal(r.min,min);assert.equal(r.max,max);
  assert.equal(r.lowest.join(','),axes.filter((a,i)=>expected[i]===min).map(a=>a.id).join(','));
  assert.equal(r.highest.join(','),axes.filter((a,i)=>expected[i]===max).map(a=>a.id).join(','));
  const classes=[r.resources,r.consolidate,r.vigilance].flat();
  assert.equal(classes.length,5);assert.equal(new Set(classes).size,5);
  for(let i=0;i<5;i++){
    const id=axes[i].id,s=expected[i];
    assert.equal(r.resources.includes(id),s>=75);
    assert.equal(r.consolidate.includes(id),s>=50&&s<75);
    assert.equal(r.vigilance.includes(id),s<50);
    assert.equal(classify(s),s>=75?'Ressource perçue':s>=50?'À consolider':'Point de vigilance');
  }
  if(min===max)allEqual++;
  if(r.lowest.length>1)tiedMin++;
  if(mean>=75&&min<50){weakHighAvg++;assert.ok(r.vigilance.length);}
  minObserved=Math.min(minObserved,min);maxObserved=Math.max(maxObserved,max);
}
assert.equal(minObserved,25);assert.equal(maxObserved,100);
console.log(JSON.stringify({status:'PASS',combinations:4**10,minObserved,maxObserved,allEqual,tiedMin,weakHighAvg,invalidCases:8},null,2));
