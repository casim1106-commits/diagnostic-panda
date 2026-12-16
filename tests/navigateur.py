"""Tests locaux, sans connexion à un site commercial. Python + Playwright/Chromium."""
import json, os, sys, threading, traceback
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("PANDA_TEST_OUTPUT", str(ROOT.parent/"panda-livrables"))).resolve()
OUT.mkdir(parents=True,exist_ok=True)
(OUT/"captures").mkdir(exist_ok=True)
os.chdir(ROOT)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path=='/test-parent':
            html=b'''<!doctype html><html lang="fr"><head><meta charset="utf-8"></head><body><iframe title="PANDA" src="/" style="width:100%;height:500px;border:0"></iframe><script>window.messages=[];addEventListener('message',e=>{window.messages.push({data:e.data,origin:e.origin});if(e.origin===location.origin&&Number.isFinite(e.data.height)) document.querySelector('iframe').style.height=e.data.height+'px';})</script></body></html>'''
            self.send_response(200);self.send_header('Content-type','text/html');self.end_headers();self.wfile.write(html)
        else: super().do_GET()
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{server.server_port}'
results=[]
def check(name,fn):
    try: fn();results.append({'test':name,'status':'PASS'});print('PASS',name,flush=True)
    except Exception as e:
        results.append({'test':name,'status':'FAIL','detail':str(e),'traceback':traceback.format_exc()})
        print('FAIL',name,e,flush=True)
        print(traceback.format_exc(),flush=True)
        try: page.screenshot(path=str(OUT/f'captures/echec_{len(results):02d}.png'),full_page=True)
        except Exception: pass
def require(cond,msg='Assertion failed'):
    assert cond,msg
with sync_playwright() as pw:
    browser_path=os.environ.get('PANDA_CHROMIUM_PATH')
    browser=pw.chromium.launch(**({'executable_path':browser_path} if browser_path else {}))
    context=browser.new_context(viewport={'width':1280,'height':1000},reduced_motion='reduce')
    page=context.new_page()
    errors=[];external=[];requests=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('request',lambda r: (requests.append(r.url),external.append(r.url) if not r.url.startswith(URL) else None))
    page.route('**/*',lambda route: route.continue_() if route.request.url.startswith(URL) else route.abort())
    page.goto(URL)
    page.evaluate('document.fonts.ready')
    require(page.locator('#startBtn').is_enabled())
    page.screenshot(path=str(OUT/'captures/01_accueil.png'),full_page=True)
    def complete(p,values):
        for v in values:
            p.locator('.opt').nth(v).click()
            p.locator('#btnNext').click()
        require(p.locator('#s2').is_visible())
    def vals(p): return [int(x.split('/')[0]) for x in p.locator('.score-val').all_text_contents()]
    def restart(p):
        p.get_by_role('button',name='Refaire le diagnostic').click()
        require(p.locator('#s0').is_visible() and p.locator('#prenomInput').input_value()=='')
    def start(p): p.locator('#startBtn').click()
    def fresh(p):
        p.goto(URL)
        p.evaluate('document.fonts.ready')
        require(p.locator('#s0').is_visible(), 'Accueil non visible après rechargement')
    def minimum():
        fresh(page);start(page)
        require(page.locator('#btnNext').is_disabled() and page.locator('#btnBack').is_disabled())
        page.screenshot(path=str(OUT/'captures/02_question.png'),full_page=True)
        complete(page,[3]*10)
        require(vals(page)==[25]*5)
        require('même score' in page.locator('#profilBanner').inner_text())
        require('Points de vigilance' in page.locator('#profilBanner').inner_text())
        require(page.locator('#radarChart svg').count()==1)
    check('Minimum sans prénom, boutons désactivés et égalité',minimum)
    def maximum():
        fresh(page);start(page);complete(page,[3]*10)
        restart(page);start(page);complete(page,[0]*10)
        require(vals(page)==[100]*5)
        require('Aucun à ce seuil' in page.locator('#profilBanner').inner_text())
        require('Priorité de réflexion à explorer' not in page.locator('#reflections').inner_text())
        require(page.locator('#radarChart svg').count()==1)
    check('Redémarrage et maximum',maximum)
    def mixed():
        fresh(page);page.locator('#prenomInput').fill('Alex');start(page)
        complete(page,[0,0,1,1,3,3,0,0,0,0])
        require(vals(page)==[100,75,25,100,100], f'Scores reçus : {vals(page)}')
        banner=page.locator('#profilBanner').inner_text()
        require('80/100' in banner, f'Moyenne 80/100 non affichée : {banner}')
        require('Énergie & Récupération' in banner, 'Dimension Énergie absente')
        # inner_text applique text-transform: uppercase; text_content contrôle le prénom réel.
        require('Alex' in (page.locator('#prenomResult').text_content() or ''), 'Prénom non repris')
        require(page.locator('#radarChart svg').count()==1, 'Un radar unique était attendu')
        page.locator('#resultTitle').scroll_into_view_if_needed()
        page.screenshot(path=str(OUT/'captures/03_radar.png'))
        page.locator('#reflections').scroll_into_view_if_needed()
        page.screenshot(path=str(OUT/'captures/04_pistes.png'))
        page.locator('#ctaSection').scroll_into_view_if_needed()
        page.screenshot(path=str(OUT/'captures/05_ressources.png'))
        page.screenshot(path=str(OUT/'captures/06_resultats_complets.png'),full_page=True)
    check('Moyenne élevée et énergie faible; prénom facultatif; radar unique',mixed)
    def printpdf():
        fresh(page);start(page);complete(page,[0,0,1,1,3,3,0,0,0,0])
        page.pdf(path=str(OUT/'exemple-resultats.pdf'),format='A4',print_background=True)
        require((OUT/'exemple-resultats.pdf').stat().st_size>5000)
    check('PDF généré par Chromium avec styles impression',printpdf)
    def links():
        fresh(page);start(page);complete(page,[0]*10)
        data=page.locator('#ctaSection a').evaluate_all('(links)=>links.map(a=>[a.href,a.target,a.rel])')
        require(data==[['https://atelierdecouverte.stephane-vachet.com/inscription','_blank','noopener noreferrer'],['https://atelierdecouverte.stephane-vachet.com/inscription-3batteries','_blank','noopener noreferrer']])
        require(page.locator('input[type=email]').count()==0)
        require(page.locator('#ctaSection').inner_text().find('37 €')>=0)
        # Intercepte les API de partage; aucun partage réel.
        page.evaluate("Object.defineProperty(navigator,'share',{configurable:true,value:undefined});Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});")
        page.locator('#shareBtn').click()
        require(page.locator('#shareLink').input_value()=='https://casim1106-commits.github.io/diagnostic-panda/')
        require(page.locator('#shareLink').is_visible())
    check('CTA, prix 37€, lien sans score et absence de champ email (destination non testée)',links)
    def back():
        fresh(page);start(page)
        page.locator('.opt').nth(1).click();page.locator('#btnNext').click()
        page.locator('#btnBack').click()
        require(page.locator('.opt').nth(1).get_attribute('aria-pressed')=='true')
        page.locator('.opt').nth(2).click();page.locator('#btnNext').click()
        complete(page,[0]*9)
        require(vals(page)==[75,100,100,100,100])
    check('Précédent puis modification de réponse',back)
    def ties():
        fresh(page);start(page);complete(page,[2,2,2,2,1,1,0,0,1,1])
        require(vals(page)==[50,50,75,100,75])
        require('à égalité' in page.locator('#profilBanner').inner_text())
        require(page.locator('#reflections').inner_text().count('Priorité de réflexion à explorer')==2)
    check('Égalité partielle et priorités cohérentes',ties)
    def failradar():
        fresh(page)
        # Expression enveloppée : ne pas renvoyer une fonction que Playwright invoquerait.
        page.evaluate("() => {window.originalRadar=buildRadar; buildRadar=()=>{throw new Error('test radar')};}")
        try:
            start(page);complete(page,[1]*10)
            require(vals(page)==[75]*5, f'Scores après panne : {vals(page)}')
            require(page.locator('#radarFallback').is_visible(), 'Message de secours absent')
            require(page.locator('#reflections article').count()==5, 'Pistes de réflexion perdues')
        finally:
            page.evaluate('() => {buildRadar=window.originalRadar; delete window.originalRadar;}')
        restart(page);start(page);complete(page,[0]*10)
        require(page.locator('#radarChart svg').count()==1 and not page.locator('#radarFallback').is_visible(), 'Radar non restauré après redémarrage')
    check('Panne simulée du radar: texte disponible, redémarrage normal',failradar)
    def keyboard():
        fresh(page)
        page.locator('#startBtn').focus();page.keyboard.press('Enter')
        require(page.locator('#questionText').evaluate('(e)=>document.activeElement===e'))
        page.keyboard.press('Tab');require(page.locator('.opt').first.evaluate('(e)=>document.activeElement===e'))
        page.keyboard.press('Space');require(page.locator('.opt').first.get_attribute('aria-pressed')=='true')
        require(page.locator('#btnNext').is_enabled())
        for _ in range(4): page.keyboard.press('Tab')
        require(page.locator('#btnNext').evaluate('(e)=>document.activeElement===e'), 'Le bouton Suivant ne reçoit pas le focus par Tab')
        page.keyboard.press('Enter')
        require(page.locator('#qCount').inner_text()=='2 / 10')
    check('Navigation clavier et gestion du focus',keyboard)
    def mobile():
        m=browser.new_page(viewport={'width':360,'height':800},is_mobile=True,has_touch=True,reduced_motion='reduce')
        m.on('pageerror',lambda e: errors.append(str(e)))
        m.on('request',lambda r: external.append(r.url) if not r.url.startswith(URL) else None)
        m.route('**/*',lambda route: route.continue_() if route.request.url.startswith(URL) else route.abort())
        m.goto(URL);m.evaluate('document.fonts.ready')
        require(m.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        m.screenshot(path=str(OUT/'captures/07_mobile_accueil.png'),full_page=True)
        start(m);m.screenshot(path=str(OUT/'captures/08_mobile_question.png'),full_page=True)
        complete(m,[0,1,1,1,3,2,0,1,2,1])
        require(m.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        require(m.locator('#radarChart svg').is_visible())
        m.screenshot(path=str(OUT/'captures/09_mobile_resultats.png'),full_page=True)
        m.close()
    check('Mobile 360 px sans débordement horizontal',mobile)
    def iframe():
        p=context.new_page()
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.on('request',lambda r: (requests.append(r.url),external.append(r.url) if not r.url.startswith(URL) else None))
        p.route('**/*',lambda route: route.continue_() if route.request.url.startswith(URL) else route.abort())
        p.goto(URL+'/test-parent')
        f=p.frame_locator('iframe')
        f.locator('#startBtn').click()
        for v in [2]*10:
            f.locator('.opt').nth(v).click();f.locator('#btnNext').click()
        require(f.locator('#s2').is_visible())
        p.wait_for_function('window.messages.length>1')
        data=p.evaluate('window.messages')
        require(all(set(m['data'])=={'height'} and m['origin']==URL for m in data))
        require(all(isinstance(m['data']['height'],int) for m in data))
        p.close()
    check('Iframe locale : uniquement des messages de hauteur ciblés',iframe)
    def privacy():
        require(not external, str(external))
        require(not errors,str(errors))
        require(page.evaluate("localStorage.length===0 && sessionStorage.length===0 && document.cookie===''"))
    check('Aucune requête externe ni cookie/stockage; aucune erreur JS',privacy)
    browser.close()
server.shutdown()
(OUT/'tests-navigateur.json').write_text(json.dumps({'tests':results,'requests_locales':sorted(set(requests)),'requests_externes':external,'erreurs_js':errors},ensure_ascii=False,indent=2))
sys.exit(int(any(x['status']=='FAIL' for x in results)))
