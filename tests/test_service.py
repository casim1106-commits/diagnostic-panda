"""Tests API, envoi simulé SMTP et PDF sans trafic extérieur."""
import base64, json, os, sys, unittest, email
from io import BytesIO
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from serveur import App
from bilan import make_pdf, priority, avg, validate_scores
from pypdf import PdfReader

SCORES={'role':100,'equipe':75,'energie':25,'decision':100,'cap':100}
def call(app,path,body=None,origin=None,ip='127.0.0.1',host=None,method=None):
    data=json.dumps(body).encode() if body is not None else b''
    en={'REQUEST_METHOD':method or ('POST' if body is not None else 'GET'),'PATH_INFO':path,
        'HTTP_HOST':host or (app.public_origin.split('://')[-1] if app.public_origin else '127.0.0.1:8000'),
        'HTTP_ORIGIN':app.public_origin if origin is None else origin,'REMOTE_ADDR':ip,'CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(data)),'wsgi.input':BytesIO(data)}
    seen={}
    def start(status,headers):seen['status']=int(status.split()[0]);seen['headers']=dict(headers)
    raw=b''.join(app(en,start));parsed=json.loads(raw) if seen['headers']['Content-Type'].startswith('application/json') else raw
    return seen['status'],parsed,seen['headers']
class Service(unittest.TestCase):
    def setUp(self):self.a=App('demo',{'PANDA_PUBLIC_ORIGIN':'http://127.0.0.1:8000'})
    def request(self,marketing=False,email='alex@example.test'):
        status,data,_=call(self.a,'/api/report/request',{'email':email,'marketing':marketing});self.assertEqual(status,200,data);return data
    def verify(self,issued,**kw):
        req={'challenge':issued['challenge'],'code':issued['demo_code'],'scores':SCORES,'prenom':'Alex',**kw}
        return call(self.a,'/api/report/verify',req)
    def test_config_demo_and_disabled(self):
        self.assertEqual(call(self.a,'/api/config')[1]['mode'],'demo')
        d=App('disabled',{});self.assertFalse(call(d,'/api/config')[1]['enabled'])
        self.assertEqual(call(d,'/api/report/request',{'email':'alex@example.test','marketing':False})[0],403)
    def test_demo_cannot_send_to_real_address(self):
        self.assertEqual(call(self.a,'/api/report/request',{'email':'x@exemple.fr','marketing':False})[0],400)
    def test_demo_origin_and_host(self):
        self.assertEqual(call(self.a,'/api/report/request',{'email':'alex@example.test','marketing':False},origin='https://other.invalid')[0],403)
        self.assertEqual(call(self.a,'/api/config',ip='10.1.1.1')[0],403)
        self.assertEqual(call(self.a,'/api/config',host='other.invalid')[0],403)
    def test_validation_of_fields(self):
        for addr in ('invalid','x@y','bad\n@example.test','a..b@example.test'):
            self.assertEqual(call(self.a,'/api/report/request',{'email':addr,'marketing':False})[0],400)
        self.assertEqual(call(self.a,'/api/report/request',{'email':'alex@example.test','marketing':False,'scores':SCORES})[0],400)
        self.assertEqual(call(self.a,'/api/report/request',{'email':'alex@example.test','marketing':'false'})[0],400)
    def test_scores_invalid_and_wrong_code(self):
        code=self.request();self.assertEqual(self.verify(code,scores={'role':25})[0],400)
        wrong='111111' if code['demo_code']!='111111' else '222222'
        self.assertEqual(self.verify(code,code=wrong)[0],400)
        self.assertEqual(self.verify(code)[0],200)
    def test_code_expiration(self):
        code=self.request();self.a.challenges[code['challenge']]['expires']=0
        self.assertEqual(self.verify(code)[0],400)
    def test_attempts_limited(self):
        code=self.request();wrong='111111' if code['demo_code']!='111111' else '222222'
        for _ in range(5):self.assertEqual(self.verify(code,code=wrong)[0],400)
        self.assertEqual(self.verify(code)[0],400)
    def test_no_marketing_and_pdf(self):
        with patch.object(self.a,'subscribe',side_effect=AssertionError('CRM forbidden')) as crm:
            c=self.request();status,b,h=self.verify(c);self.assertEqual(status,200,b);self.assertFalse(crm.called)
            self.assertEqual(b['marketing'],'not_requested');self.assertEqual(b['report'],'simulated');self.assertEqual(h['Cache-Control'],'no-store')
            pdf=base64.b64decode(b['pdf']);reader=PdfReader(BytesIO(pdf));self.assertEqual(len(reader.pages),3)
            text='\n'.join(p.extract_text() for p in reader.pages);self.assertIn('Alex',text);self.assertIn('80/100',text);self.assertIn('25/100',text);self.assertNotIn('alex@example.test',text)
            self.assertEqual(self.verify(c)[0],400);self.assertFalse(self.a.challenges)
    def test_optional_marketing_demo(self):
        code=self.request(True);status,b,_=self.verify(code);self.assertEqual(status,200);self.assertEqual(b['marketing'],'simulated')
    def test_rate_limit(self):
        for _ in range(5):self.request()
        self.assertEqual(call(self.a,'/api/report/request',{'email':'alex@example.test','marketing':False})[0],429)
    def test_no_file_access(self):
        for file in ('/serveur.py','/.env','/bilan.py','/../serveur.py','/tests/test_service.py'):
            self.assertEqual(call(self.a,file)[0],404)
        status,body,headers=call(self.a,'/');self.assertEqual(status,200);self.assertIn('frame-ancestors',headers['Content-Security-Policy'])
    def test_smtp_config_fails_closed(self):
        with self.assertRaises(ValueError):App('smtp',{})
    def test_smtp_mock_two_messages_and_attachment(self):
        cfg={'PANDA_PUBLIC_ORIGIN':'https://diagnostic.example.test','PANDA_PUBLIC_URL':'https://diagnostic.example.test/',
            'PANDA_PRIVACY_URL':'https://diagnostic.example.test/privacy','PANDA_SMTP_FROM':'panda@example.test',
            'PANDA_SMTP_HOST':'smtp.example.test','PANDA_SMTP_USER':'sender','PANDA_SMTP_PASSWORD':'FAKE_TEST_SECRET'}
        a=App('smtp',cfg)
        with patch('serveur.smtplib.SMTP_SSL') as smtp:
            mail=smtp.return_value.__enter__.return_value
            status,resp,_=call(a,'/api/report/request',{'email':'alex@example.test','marketing':True});self.assertEqual(status,200,resp)
            self.assertNotIn('demo_code',resp);self.assertEqual(mail.send_message.call_count,1)
            first=mail.send_message.call_args.args[0]
            self.assertFalse(first.is_multipart());self.assertNotIn('80/100',first.get_content())
            import re
            code=re.search(r'code est : (\d{6})',first.get_content()).group(1)
            status,b,_=call(a,'/api/report/verify',{'challenge':resp['challenge'],'code':code,'scores':SCORES,'prenom':'Alex'})
            self.assertEqual(status,200,b);self.assertNotIn('pdf',b);self.assertEqual(b['marketing'],'not_requested')
            self.assertEqual(mail.send_message.call_count,2);second=mail.send_message.call_args.args[0]
            self.assertEqual(second['To'],'alex@example.test');attachment=list(second.iter_attachments())[0];self.assertEqual(attachment.get_content_type(),'application/pdf');self.assertEqual(len(PdfReader(BytesIO(attachment.get_payload(decode=True))).pages),3)
    def test_smtp_failure_does_not_claim_success(self):
        cfg={'PANDA_PUBLIC_ORIGIN':'https://diagnostic.example.test','PANDA_PUBLIC_URL':'https://diagnostic.example.test/',
            'PANDA_PRIVACY_URL':'https://diagnostic.example.test/privacy','PANDA_SMTP_FROM':'panda@example.test','PANDA_SMTP_HOST':'smtp.example.test','PANDA_SMTP_USER':'sender','PANDA_SMTP_PASSWORD':'FAKE_TEST_SECRET'}
        a=App('smtp',cfg)
        with patch('serveur.smtplib.SMTP_SSL',side_effect=OSError('fake')):
            status,data,_=call(a,'/api/report/request',{'email':'alex@example.test','marketing':False});self.assertEqual(status,503);self.assertFalse(a.challenges)
    def test_pdf_variants(self):
        for values in ([25]*5,[100]*5,[50,50,75,100,75],[25,38,38,25,25],[88,75,38,88,63]):
            scores=dict(zip(SCORES,values));pdf=make_pdf(scores,'Alexandre-Antoine Maximilien')
            self.assertEqual(len(PdfReader(BytesIO(pdf)).pages),3);self.assertEqual(avg(scores),int(sum(values)/5+.5))
        self.assertEqual(priority(dict.fromkeys(SCORES,25))[0],'À toi de choisir')
        self.assertEqual(priority(dict(zip(SCORES,[25,25,75,100,75])))[0],'Plusieurs priorités à égalité')
if __name__=='__main__':unittest.main(verbosity=2)
