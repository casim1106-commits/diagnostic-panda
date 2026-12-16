"""Recette Chromium locale V3, sans SMTP, ni paiement, ni partage réel."""
import base64, json, os, sys, threading, traceback
from pathlib import Path
from wsgiref.simple_server import make_server
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from serveur import App, QuietHandler

OUT=Path(os.environ.get('PANDA_TEST_OUTPUT',str(ROOT.parent/'PANDA-V3-recette'))).resolve()
OUT.mkdir(parents=True,exist_ok=True)
CAP=OUT/'captures';CAP.mkdir(exist_ok=True)
# Listen first to learn OS-assigned port, then bind config to the exact origin.
server=make_server('127.0.0.1',0,lambda e,s:[],handler_class=QuietHandler)
URL=f'http://127.0.0.1:{server.server_port}'
app=App('demo',{'PANDA_PUBLIC_ORIGIN':URL,'PANDA_PARENT_ORIGIN':URL,
  'PANDA_PUBLIC_URL':'https://diagnostic.example.test/','PANDA_MASTERCLASS_URL':'https://diagnostic.example.test/masterclass','PANDA_COCKPIT_URL':'https://diagnostic.example.test/cockpit','PANDA_PRIVACY_URL':'https://diagnostic.example.test/confidentialite'})
def wsgi(e,s):
    if e.get('PATH_INFO')=='/test-parent':
        data=b'<!doctype html><html lang="fr"><body><iframe title="PANDA" src="/" style="width:100%;height:500px;border:0"></iframe><script>window.messages=[];addEventListener("message",e=>{window.messages.push({data:e.data,origin:e.origin});if(e.origin===location.origin&&e.source===document.querySelector("iframe").contentWindow&&Number.isFinite(e.data.height))document.querySelector("iframe").style.height=e.data.height+"px"})</script></body></html>'
        s('200 OK',[('Content-Type','text/html'),('Content-Length',str(len(data)))]);return [data]
    return app(e,s)
server.set_app(wsgi);threading.Thread(target=server.serve_forever,daemon=True).start()
results=[];requests=[];errors=[];external=[]

def require(cond,msg='Assertion failed'):
    assert cond,msg

def check(name,fn,page=None):
    try:fn();results.append({'test':name,'status':'PASS'});print('PASS',name,flush=True)
    except Exception as e:
        detail=traceback.format_exc();results.append({'test':name,'status':'FAIL','detail':detail});print('FAIL',name,e,flush=True)
        if page:
            try:page.screenshot(path=str(CAP/f'echec_{len(results):02d}.png'),full_page=True)
            except Exception:pass

def monitor(context):
    context.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))))
    def route(r):
        if r.request.url.startswith(URL+'/'):
            requests.append({'method':r.request.method,'url':r.request.url.split('?')[0],'body':r.request.post_data_json if r.request.method=='POST' else None});r.continue_()
        else:external.append(r.request.url);r.abort()
    context.route('**/*',route)

try:
 with sync_playwright() as pw:
    binary=os.environ.get('PANDA_CHROMIUM_PATH')
    browser=pw.chromium.launch(**({'executable_path':binary} if binary else {}))
    ctx=browser.new_context(viewport={'width':1280,'height':1000},reduced_motion='reduce')
    monitor(ctx);page=ctx.new_page()
    def fresh(p=page):
        p.goto(URL);p.evaluate('document.fonts.ready');p.locator('#startBtn').wait_for(state='visible')
    def start(p=page):p.locator('#startBtn').click()
    def complete(vals,p=page):
        for v in vals:p.locator('.opt').nth(v).click();p.locator('#btnNext').click()
        p.locator('#s2').wait_for(state='visible')
    def scores(p=page):return [int(x.split('/')[0]) for x in p.locator('.score-val').all_text_contents()]
    def result(vals,p=page,name=''):
        fresh(p)
        if name:p.locator('#prenomInput').fill(name)
        start(p);complete(vals,p)
        p.locator('#emailForm').wait_for(state='visible')
    def minimum():
        fresh();page.screenshot(path=str(CAP/'01_accueil.png'),full_page=True);start()
        require(page.locator('#btnNext').is_disabled() and page.locator('#btnBack').is_disabled())
        page.screenshot(path=str(CAP/'02_question.png'),full_page=True);complete([3]*10)
        require(scores()==[25]*5);require('Choisis une dimension' in page.locator('#firstStep').inner_text())
    check('Minimum, prénom facultatif, départ et égalités',minimum,page)
    def repeat():
        result([3]*10);page.get_by_role('button',name='Refaire le diagnostic').click();start();complete([0]*10)
        require(scores()==[100]*5);require(page.locator('#radarChart svg').count()==1)
    check('Redémarrage et maximum',repeat,page)
    def mixed():
        result([0,0,1,1,3,3,0,0,0,0],name='Alex')
        require(scores()==[100,75,25,100,100]);require(page.locator('#overviewAvg').inner_text()=='80/100')
        require('Énergie & Récupération' in page.locator('#firstStep').inner_text());require('Alex' in page.locator('#prenomResult').text_content())
        page.locator('#resultTitle').scroll_into_view_if_needed();page.screenshot(path=str(CAP/'03_resultats.png'),full_page=True)
        page.locator('#reportCard').scroll_into_view_if_needed();page.screenshot(path=str(CAP/'04_bilan_email.png'))
    check('Résultats libres, moyenne élevée et vigilance',mixed,page)
    def back():
        fresh();start();page.locator('.opt').nth(1).click();page.locator('#btnNext').click();page.locator('#btnBack').click()
        require(page.locator('.opt').nth(1).get_attribute('aria-pressed')=='true');page.locator('.opt').nth(2).click();page.locator('#btnNext').click();complete([0]*9)
        require(scores()==[75,100,100,100,100])
    check('Précédent puis correction',back,page)
    def equals():
        result([2,2,2,2,1,1,0,0,1,1]);require(scores()==[50,50,75,100,75]);require('égalité' in page.locator('#firstStep').inner_text())
    check('Égalité partielle : pas de priorité artificielle',equals,page)
    def broken():
        fresh();page.evaluate('()=>{window.originalRadar=buildRadar;buildRadar=()=>{throw Error("test radar")}}');start();complete([1]*10)
        require(page.locator('#radarFallback').is_visible());require(page.locator('#reflections article').count()==5)
        page.evaluate('()=>{buildRadar=window.originalRadar}');page.get_by_role('button',name='Refaire le diagnostic').click();start();complete([0]*10)
        require(page.locator('#radarChart svg').count()==1)
    check('Panne radar et reprise',broken,page)
    def keyboard():
        fresh();page.locator('#startBtn').focus();page.keyboard.press('Enter');require(page.locator('#questionText').evaluate('(e)=>document.activeElement===e'))
        page.keyboard.press('Tab');require(page.locator('.opt').first.evaluate('(e)=>document.activeElement===e'))
        page.keyboard.press('Space');require(page.locator('#btnNext').is_enabled());page.locator('#btnNext').focus();page.keyboard.press('Enter');require(page.locator('#qCount').inner_text()=='2 / 10')
    check('Navigation clavier et focus',keyboard,page)
    def email_flow():
        result([0,0,1,1,3,3,0,0,0,0],name='Alex')
        require(page.locator('#marketingConsent').is_checked()==False)
        page.locator('#reportEmail').fill('alex@example.test');page.locator('#requestCodeBtn').click()
        page.locator('#codeForm').wait_for(state='visible');code=page.locator('#demoCode').inner_text().split()[-1]
        wrong='111111' if code!='111111' else '222222'
        page.locator('#reportCode').fill(wrong);page.locator('#verifyCodeBtn').click();page.wait_for_function("document.getElementById('reportStatus').textContent.includes('incorrect')")
        page.locator('#reportCode').fill(code)
        with page.expect_response(lambda r:r.url.endswith('/api/report/verify') and r.status==200) as response:
            page.locator('#verifyCodeBtn').click()
        data=response.value.json();pdf=base64.b64decode(data['pdf']);require(pdf.startswith(b'%PDF'));require(data['marketing']=='not_requested')
        (OUT/'exemple-bilan-v3.pdf').write_bytes(pdf)
        page.locator('#demoDownload').wait_for(state='visible');require('Aucun email réel' in page.locator('#reportStatus').inner_text())
        page.screenshot(path=str(CAP/'05_bilan_genere.png'),full_page=True)
        page.get_by_role('button',name='Refaire le diagnostic').click()
        require(page.locator('#reportEmail').input_value()=='' and page.locator('#reportCode').input_value()=='');require(not page.locator('#demoDownload').is_visible())
    check('Consentement facultatif, code erroné, PDF réel de démo et purge',email_flow,page)
    def consent():
        result([0]*10);page.locator('#reportEmail').fill('marketing@example.test');page.locator('#marketingConsent').check();page.locator('#requestCodeBtn').click()
        page.locator('#codeForm').wait_for(state='visible');code=page.locator('#demoCode').inner_text().split()[-1];page.locator('#reportCode').fill(code)
        with page.expect_response(lambda r:r.url.endswith('/api/report/verify') and r.status==200) as response:page.locator('#verifyCodeBtn').click()
        require(response.value.json()['marketing']=='simulated')
    check('Consentement commercial séparé, simulation CRM',consent,page)
    def mobile():
        mctx=browser.new_context(viewport={'width':360,'height':800},is_mobile=True,has_touch=True,reduced_motion='reduce');monitor(mctx);m=mctx.new_page()
        fresh(m);require(m.evaluate('document.documentElement.scrollWidth <= innerWidth'));m.screenshot(path=str(CAP/'06_mobile_accueil.png'),full_page=True)
        start(m);require(m.evaluate('document.documentElement.scrollWidth <= innerWidth'));m.screenshot(path=str(CAP/'07_mobile_question.png'),full_page=True)
        complete([0,1,1,1,3,2,0,1,2,1],m);m.locator('#emailForm').wait_for(state='visible');require(m.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        m.screenshot(path=str(CAP/'08_mobile_resultats.png'),full_page=True);m.locator('#reportCard').scroll_into_view_if_needed();m.screenshot(path=str(CAP/'09_mobile_email.png'));mctx.close()
    check('Mobile 360 px, questionnaire et formulaire sans débordement',mobile,page)
    def print_page():
        result([0,0,1,1,3,3,0,0,0,0]);page.pdf(path=str(OUT/'impression-resultats-libres.pdf'),format='A4',print_background=True,prefer_css_page_size=True)
        require((OUT/'impression-resultats-libres.pdf').stat().st_size>5000)
    check('Impression standard avec nouvelles marges A4',print_page,page)
    def links():
        result([0]*10);hrefs=page.locator('#ctaSection a').evaluate_all('(links)=>links.map(a=>[a.href,a.target,a.rel])')
        require(len(hrefs)==2);require('37 €' in page.locator('#ctaSection').inner_text())
        require(all(a[1:] == ['_blank','noopener noreferrer'] and 'example.test' in a[0] for a in hrefs))
        page.evaluate("()=>{Object.defineProperty(navigator,'share',{configurable:true,value:undefined});Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined})}");page.locator('#shareBtn').click()
        require(page.locator('#shareLink').input_value()=='https://diagnostic.example.test/')
    check('Liens configurés et partage URL seule (sans navigation réelle)',links,page)
    def iframe():
        p=ctx.new_page();p.goto(URL+'/test-parent');f=p.frame_locator('iframe');f.locator('#startBtn').wait_for();
        p.wait_for_function('window.messages.length>0');f.locator('#startBtn').click();p.wait_for_timeout(150)
        for msg in p.evaluate('window.messages'):
            require(msg['origin']==URL and list(msg['data'])==['height'])
        p.close()
    check('Iframe locale autorisée : hauteur seule',iframe,page)
    def privacy():
        require(not external,repr(external));require(not errors,repr(errors));require(not ctx.cookies());require(page.evaluate('localStorage.length===0 && sessionStorage.length===0'))
        for req in requests:
            if req['method']=='POST':
                keys=set(req['body']);require(keys=={'email','marketing'} if req['url'].endswith('/request') else keys=={'challenge','code','scores','prenom'})
    check('Aucune requête externe, cookie, stockage ni erreur JS ; payload minimal',privacy,page)
    browser.close()
finally:
 server.shutdown();server.server_close()
 # Do not record emails, codes or scores in the test report.
 safe_requests=sorted({r['method']+' '+r['url'] for r in requests})
 (OUT/'tests-navigateur-v3.json').write_text(json.dumps({'tests':results,'requests_locales':safe_requests,'requests_externes':external,'erreurs_js':errors},ensure_ascii=False,indent=2),encoding='utf-8')
 if results and any(t['status']=='FAIL' for t in results):sys.exit(1)
