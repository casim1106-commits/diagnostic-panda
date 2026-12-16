"""PANDA V3 WSGI. Local demo by default: no SMTP, no real contacts.
For a public service use a managed WSGI server behind HTTPS and configure explicit secrets.
"""
from __future__ import annotations
import argparse, base64, hashlib, hmac, json, os, re, secrets, smtplib, ssl, threading, time
from collections import defaultdict, deque
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from wsgiref.simple_server import make_server, WSGIRequestHandler
from bilan import make_pdf, validate_scores, clean_name
ROOT=Path(__file__).resolve().parent
EMAIL=re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
TTL=600
CONSENT_TEXT_VERSION='panda-conseils-v1-2026-12-16'
MAX_BODY=4096
MAX_CHALLENGES=120
class ApiError(Exception):
    def __init__(self,status,message): self.status=status;self.message=message

def https_url(s):
    if not s: return ''
    p=urlsplit(s)
    if p.scheme!='https' or not p.hostname or p.username or p.password or '\r' in s or '\n' in s: raise ValueError('URL HTTPS attendue')
    return s
def origin(value, demo=False):
    if not value:return ''
    p=urlsplit(value)
    if p.path not in ('','/') or p.query or p.fragment or p.username or p.password or not p.netloc: raise ValueError('Origine sans chemin ni paramètres attendue')
    if p.scheme!='https' and not (demo and p.scheme=='http' and p.hostname=='127.0.0.1'): raise ValueError('HTTPS obligatoire')
    return f'{p.scheme}://{p.netloc}'
def email_addr(value,demo=False):
    if not isinstance(value,str):raise ApiError(400,'Saisis une adresse email valide.')
    value=value.strip()
    if len(value)>254 or not EMAIL.fullmatch(value) or '..' in value or value.split('@')[0].endswith('.') or value.startswith('.') or len(value.split('@')[0])>64:
        raise ApiError(400,'Saisis une adresse email valide.')
    local,domain=value.rsplit('@',1)
    if any(v.startswith('-') or v.endswith('-') or len(v)>63 for v in domain.split('.')):raise ApiError(400,'Saisis une adresse email valide.')
    if demo and domain.lower()!='example.test':raise ApiError(400,'En démonstration, utilise une adresse fictive @example.test.')
    return local+'@'+domain.lower()
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
class App:
    def __init__(self, mode='disabled', env=None):
        self.env=os.environ if env is None else env
        if mode not in ('disabled','demo','smtp'):raise ValueError('Mode invalide')
        self.mode=mode;self.lock=threading.RLock();self.secret=secrets.token_bytes(32);self.challenges={};self.rate=defaultdict(deque)
        self.public_origin=origin(self.env.get('PANDA_PUBLIC_ORIGIN',''),mode=='demo')
        if mode=='demo' and not self.public_origin: self.public_origin='http://127.0.0.1:8000'
        if mode=='demo' and not self.public_origin.startswith('http://127.0.0.1:'):raise ValueError('Démo exclusivement sur 127.0.0.1.')
        self.parent_origin=origin(self.env.get('PANDA_PARENT_ORIGIN',''),mode=='demo')
        self.public_url=https_url(self.env.get('PANDA_PUBLIC_URL',''))
        self.masterclass_url=https_url(self.env.get('PANDA_MASTERCLASS_URL',''))
        self.cockpit_url=https_url(self.env.get('PANDA_COCKPIT_URL',''))
        self.privacy_url=https_url(self.env.get('PANDA_PRIVACY_URL',''))
        self.webhook=https_url(self.env.get('PANDA_CRM_WEBHOOK',''))
        self.webhook_secret=self.env.get('PANDA_CRM_TOKEN','')
        self.sender=self.env.get('PANDA_SMTP_FROM','')
        self.smtp_host=self.env.get('PANDA_SMTP_HOST','')
        self.smtp_port=int(self.env.get('PANDA_SMTP_PORT','465'))
        self.smtp_user=self.env.get('PANDA_SMTP_USER','')
        self.smtp_pass=self.env.get('PANDA_SMTP_PASSWORD','')
        if mode=='smtp':
            if not all([self.public_origin,self.public_url,self.privacy_url,self.sender,self.smtp_host,self.smtp_user,self.smtp_pass]):raise ValueError('Configuration HTTPS, confidentialité et SMTP incomplète. Aucun envoi activé.')
            if self.smtp_port not in (465,587):raise ValueError('SMTP TLS : port 465 ou 587 seulement.')
            email_addr(self.sender)
            if origin(urlsplit(self.public_url).scheme+'://'+urlsplit(self.public_url).netloc)!=self.public_origin:raise ValueError('URL publique et origine doivent correspondre.')
        self.marketing= (mode=='smtp' and bool(self.webhook and self.webhook_secret)) or (mode=='demo')
    def fingerprint(self,value):
        return hmac.new(self.secret,value.encode(),hashlib.sha256).hexdigest()
    def cleanup(self,now):
        for k in list(self.challenges):
            if self.challenges[k]['expires']<=now:self.challenges.pop(k,None)
        for k,q in list(self.rate.items()):
            while q and q[0]<=now-3600:q.popleft()
            if not q:del self.rate[k]
    def limited(self,keys,now):
        with self.lock:
            self.cleanup(now)
            for key,limit in keys:
                if len(self.rate.get(key,()))>=limit:raise ApiError(429,'Trop de demandes. Réessaie plus tard.')
            for key,limit in keys:self.rate[key].append(now)
    def config(self):
        return {'enabled':self.mode in ('demo','smtp'),'mode':self.mode,'marketing':self.marketing,'public_url':self.public_url,'masterclass_url':self.masterclass_url,'cockpit_url':self.cockpit_url,'privacy_url':self.privacy_url,'parent_origin':self.parent_origin}
    def send(self,email,subject,body,pdf=None):
        # Démo n'utilise aucun service externe, ne conserve pas de fichier ni email.
        if self.mode=='demo': return
        if self.mode!='smtp':raise ApiError(503,'Le service d’envoi n’est pas encore disponible.')
        msg=EmailMessage();msg['From']=self.sender;msg['To']=email;msg['Subject']=subject;msg.set_content(body)
        if pdf is not None:msg.add_attachment(pdf,maintype='application',subtype='pdf',filename='PANDA-Bilan-personnel.pdf')
        context=ssl.create_default_context()
        try:
            if self.smtp_port==465:
                with smtplib.SMTP_SSL(self.smtp_host,self.smtp_port,timeout=12,context=context) as smtp:
                    smtp.login(self.smtp_user,self.smtp_pass);smtp.send_message(msg)
            else:
                with smtplib.SMTP(self.smtp_host,self.smtp_port,timeout=12) as smtp:
                    smtp.ehlo();smtp.starttls(context=context);smtp.ehlo();smtp.login(self.smtp_user,self.smtp_pass);smtp.send_message(msg)
        except (OSError,smtplib.SMTPException):
            # Do not log email, code, result or provider's possibly sensitive exception.
            raise ApiError(503,'Le service de messagerie n’a pas confirmé l’envoi. Réessaie plus tard.')
    def request_code(self,data,ip):
        if self.mode=='disabled':raise ApiError(503,'Le service d’envoi n’est pas encore disponible.')
        if set(data)!={'email','marketing'} or type(data['marketing']) is not bool:raise ApiError(400,'Demande invalide.')
        email=email_addr(data['email'],self.mode=='demo');marketing=self.marketing and data['marketing']
        now=time.monotonic()
        self.limited([('request-global',120),('request-ip:'+self.fingerprint(ip),12),('request-email:'+self.fingerprint(email.lower()),5)],now)
        cid=secrets.token_urlsafe(32);code=f'{secrets.randbelow(1000000):06d}'
        with self.lock:
            if len(self.challenges)>=MAX_CHALLENGES:raise ApiError(429,'Trop de demandes. Réessaie plus tard.')
            self.challenges[cid]={'email':email,'hash':self.fingerprint(cid+code),'expires':now+TTL,'attempts':0,'marketing':marketing,'ip':self.fingerprint(ip)}
        try:self.send(email,'PANDA — ton code de vérification',f'Ton code est : {code}\n\nIl est valable dix minutes. Saisis-le sur la page du diagnostic. Si tu n’es pas à l’origine de cette demande, ignore ce message. Aucun résultat n’est inclus dans cet email.')
        except ApiError:
            with self.lock:self.challenges.pop(cid,None)
            raise
        response={'challenge':cid,'expires_in':TTL,'mode':self.mode}
        if self.mode=='demo':response['demo_code']=code
        return response
    def subscribe(self,email):
        if self.mode=='demo':return 'simulated'
        if not self.marketing:return 'disabled'
        # Le scénario CRM doit dédupliquer / conserver la preuve de consentement et gérer les désinscriptions.
        payload={'email':email,'tag':'PANDA-DIAGNOSTIC','marketing_consent':True,'consent_version':CONSENT_TEXT_VERSION,'verified_at':datetime.now(timezone.utc).isoformat()}
        try:
            req=Request(self.webhook,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+self.webhook_secret},method='POST')
            with build_opener(NoRedirect()).open(req,timeout=8) as resp:
                return 'accepted' if 200<=resp.status<300 else 'failed'
        except Exception:return 'failed'
    def verify(self,data,ip):
        if self.mode=='disabled':raise ApiError(503,'Le service d’envoi n’est pas encore disponible.')
        if set(data)!={'challenge','code','scores','prenom'}:raise ApiError(400,'Demande invalide.')
        cid,code=data['challenge'],data['code']
        if not isinstance(cid,str) or len(cid)!=43 or not isinstance(code,str) or not re.fullmatch(r'[0-9]{6}',code):raise ApiError(400,'Code invalide.')
        try:scores=validate_scores(data['scores']);prenom=clean_name(data['prenom'])
        except ValueError:raise ApiError(400,'Les données du bilan sont invalides.')
        now=time.monotonic();self.limited([('verify-global',450),('verify-ip:'+self.fingerprint(ip),50)],now)
        with self.lock:
            self.cleanup(now);ch=self.challenges.get(cid)
            if not ch or not hmac.compare_digest(ch['ip'],self.fingerprint(ip)):raise ApiError(400,'Code expiré ou non valide. Demande un nouveau code.')
            ch['attempts']+=1
            if not hmac.compare_digest(ch['hash'],self.fingerprint(cid+code)):
                if ch['attempts']>=5:self.challenges.pop(cid,None)
                raise ApiError(400,'Code incorrect ou expiré. Vérifie-le ou demande un nouveau code.')
            # Consume once before any side effect: concurrent/replayed requests cannot send twice.
            self.challenges.pop(cid,None)
        pdf=make_pdf(scores,prenom)
        self.send(ch['email'],'PANDA — ton bilan personnel de prise de poste',
            'Bonjour,\n\nVoici le bilan PDF que tu as demandé. Il contient tes repères, un plan sur sept jours et une fiche de réflexion. Il est personnel : conserve-le dans un endroit sûr et choisis librement si tu souhaites le partager.\n\nStéphane Vachet · PANDA',pdf)
        crm=self.subscribe(ch['email']) if ch['marketing'] else 'not_requested'
        response={'mode':self.mode,'report':'simulated' if self.mode=='demo' else 'accepted_by_mail_service','marketing':crm}
        if self.mode=='demo':response['pdf']=base64.b64encode(pdf).decode('ascii')
        return response
    def __call__(self,environ,start_response):
        method=environ.get('REQUEST_METHOD','GET');path=environ.get('PATH_INFO','/')
        def answer(status,body,ctype='application/json; charset=utf-8',extra=None):
            code={200:'OK',400:'Bad Request',403:'Forbidden',404:'Not Found',405:'Method Not Allowed',413:'Payload Too Large',429:'Too Many Requests',500:'Internal Server Error',503:'Service Unavailable'}[status]
            if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
            headers=[('Content-Type',ctype),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','strict-origin-when-cross-origin'),('X-Robots-Tag','noindex, nofollow' if self.mode!='smtp' else 'index, follow'),('Permissions-Policy','camera=(), microphone=(), geolocation=()')]
            if ctype.startswith('text/html'):
                ancestors="'self'"+(' '+self.parent_origin if self.parent_origin else '')
                headers.append(('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors "+ancestors))
            if extra:headers+=extra
            start_response(f'{status} {code}',headers);return [body]
        try:
            if self.mode=='demo' and environ.get('REMOTE_ADDR')!='127.0.0.1':raise ApiError(403,'Démo locale uniquement.')
            if self.mode in ('smtp','demo') and environ.get('HTTP_HOST')!=urlsplit(self.public_origin).netloc:raise ApiError(403,'Hôte non autorisé.')
            if method=='GET':
                if path=='/api/config':return answer(200,self.config())
                files={'/':('index.html','text/html; charset=utf-8'),'/index.html':('index.html','text/html; charset=utf-8'),'/panda.webp':('panda.webp','image/webp'),'/partage-panda.jpg':('partage-panda.jpg','image/jpeg')}
                for name in ('inter-bold.ttf','inter-regular.ttf','bebas-neue.ttf'):files['/fonts/'+name]=('fonts/'+name,'font/ttf')
                if path in files:
                    file,ctype=files[path];body=(ROOT/file).read_bytes()
                    if file=='index.html' and self.public_url:
                        fixed='https://casim1106-commits.github.io/diagnostic-panda/'
                        # deployment sets a canonical base and public assets URL; no request parameters used
                        from html import escape
                        base=self.public_url.rstrip('/')+'/'
                        body=body.decode().replace(fixed,escape(base,quote=True)).encode()
                    return answer(200,body,ctype)
                return answer(404,{'error':'Page introuvable.'})
            if method!='POST' or path not in ('/api/report/request','/api/report/verify'):raise ApiError(405,'Méthode non autorisée.')
            if environ.get('HTTP_ORIGIN')!=self.public_origin or not self.public_origin:raise ApiError(403,'Origine non autorisée.')
            if environ.get('CONTENT_TYPE','').split(';')[0]!='application/json':raise ApiError(400,'Type de demande invalide.')
            try:n=int(environ.get('CONTENT_LENGTH','0'))
            except ValueError:raise ApiError(400,'Demande invalide.')
            if n<=0 or n>MAX_BODY:raise ApiError(413,'Demande trop volumineuse.')
            try:data=json.loads(environ['wsgi.input'].read(n))
            except (ValueError,UnicodeDecodeError):raise ApiError(400,'Demande invalide.')
            if not isinstance(data,dict):raise ApiError(400,'Demande invalide.')
            ip=environ.get('REMOTE_ADDR','')
            result=self.request_code(data,ip) if path.endswith('/request') else self.verify(data,ip)
            return answer(200,result)
        except ApiError as ex:return answer(ex.status,{'error':ex.message})
        except Exception:return answer(500,{'error':'Le service est momentanément indisponible.'})

class QuietHandler(WSGIRequestHandler):
    def log_message(self,*args):pass

def create_app():
    return App(os.environ.get('PANDA_MODE','disabled'))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--demo',action='store_true');parser.add_argument('--port',type=int,default=8000);args=parser.parse_args()
    # Dedicated loopback-only recipe, never sends even if SMTP is configured in environment.
    env=dict(os.environ);env['PANDA_PUBLIC_ORIGIN']=f'http://127.0.0.1:{args.port}' if args.demo else ''
    env.pop('PANDA_PARENT_ORIGIN',None)
    app=App('demo' if args.demo else 'disabled',env)
    print(f'PANDA V3 : http://127.0.0.1:{args.port} — '+('DÉMONSTRATION, emails non envoyés' if args.demo else 'envoi désactivé'),flush=True)
    with make_server('127.0.0.1',args.port,app,handler_class=QuietHandler) as server:server.serve_forever()
