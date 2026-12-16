"""Bilan PANDA : génération en mémoire, sans sauvegarde des données personnelles."""
from io import BytesIO
from pathlib import Path
import math
from xml.sax.saxutils import escape
from datetime import date
from zoneinfo import ZoneInfo
from datetime import datetime
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from PIL import Image

ROOT=Path(__file__).resolve().parent
AXES=[
 ('role','Clarté de rôle','#315D79','Clarifie les trois attentes prioritaires avec ta hiérarchie. Demande aussi quels moyens et quelles activités peuvent être ajustés.','Confirme que tes priorités et ton périmètre restent partagés.'),
 ('equipe','Relation à l’équipe','#197B5D','Prépare un échange d’écoute : trois questions ouvertes, un fait observable et un besoin collectif à traiter.','Maintiens un temps d’écoute régulier et vérifie que les rôles restent clairs.'),
 ('energie','Énergie & récupération','#BC7043','Repère un facteur de surcharge et un temps de récupération accessible. Si nécessaire, sollicite un arbitrage sur la charge et les moyens.','Protège les temps de récupération qui fonctionnent déjà, notamment en période chargée.'),
 ('decision','Décision & légitimité','#6C8CA6','Choisis une décision récente. Identifie ce que tu pouvais décider seul, partager ou faire arbitrer.','Documente une décision et ses résultats ; vérifie tes marges de décision.'),
 ('cap','Cap & sens','#263A48','Écris ce que tu veux construire dans les six prochains mois ; distingue ce qui dépend de toi, de l’équipe et de l’organisation.','Partage ton cap et prévois un point régulier sur le sens des priorités.')
]
VALUES={25,38,50,63,75,88,100}
def validate_scores(scores):
    if not isinstance(scores,dict) or set(scores)!=set(a[0] for a in AXES) or any(type(v) is not int or v not in VALUES for v in scores.values()):
        raise ValueError('Scores invalides.')
    return {a[0]:scores[a[0]] for a in AXES}
def classify(n): return 'Ressource perçue' if n>=75 else 'À consolider' if n>=50 else 'Point de vigilance'
def avg(scores): return math.floor(sum(scores.values())/5+.5)
def priority(scores):
    lowest=min(scores.values()); tied=[a for a in AXES if scores[a[0]]==lowest]
    if len(tied)==5:return 'À toi de choisir', 'Les cinq dimensions ont le même score. Choisis l’enjeu le plus utile dans ton contexte ; le score ne permet pas de trancher.'
    if lowest>=75:return 'Entretenir tes ressources', 'Les cinq dimensions sont des ressources perçues. Préserve une pratique qui fonctionne, sans négliger les contraintes de ton contexte.'
    if len(tied)>1:return 'Plusieurs priorités à égalité', ' · '.join(a[1] for a in tied)+'. Choisis la dimension la plus importante et sur laquelle une action est réaliste.'
    return tied[0][1],tied[0][3]
def clean_name(value):
    if not isinstance(value,str): raise ValueError('Pseudonyme invalide.')
    if len(value)>30 or any(ord(c)<32 or ord(c)==127 for c in value):raise ValueError('Pseudonyme invalide.')
    return value.strip()

# Local fonts; no external request. The original subset contains French Latin characters.
for key,name in [('Inter','inter-regular.ttf'),('InterBold','inter-bold.ttf'),('Bebas','bebas-neue.ttf')]:
    pdfmetrics.registerFont(TTFont(key,str(ROOT/'fonts'/name)))
INK=colors.HexColor('#172B3D'); BLUE=colors.HexColor('#315D79'); GRAY=colors.HexColor('#506477')
GOLD=colors.HexColor('#B9784D'); LINE=colors.HexColor('#DCE4E9'); PALE=colors.HexColor('#EEF3F6'); WARM=colors.HexColor('#FFF4E8')
W,H=A4; M=40; RIGHT=W-M; CONTENT=W-2*M
PANDA=ImageReader(Image.open(ROOT/'panda.webp').convert('RGBA'))
def make_pdf(scores,prenom=''):
    scores=validate_scores(scores);prenom=clean_name(prenom)
    out=BytesIO();c=canvas.Canvas(out,pagesize=A4,pageCompression=1)
    c.setTitle('PANDA — Bilan personnel de prise de poste')
    c.setAuthor('Stéphane Vachet | PANDA');c.setSubject('Auto-réflexion et plan d’action')
    def para(text,x,top,width,size=10,leading=None,font='Inter',color=INK):
        st=ParagraphStyle('p',fontName=font,fontSize=size,leading=leading or size*1.35,textColor=color,spaceAfter=0,allowWidows=0,allowOrphans=0)
        p=Paragraph(escape(text),st);_,height=p.wrap(width,1000);p.drawOn(c,x,top-height);return top-height
    def line(x1,y,x2,color=LINE):
        c.setStrokeColor(color);c.setLineWidth(.8);c.line(x1,y,x2,y)
    def header(page,title,subtitle):
        c.setFillColor(INK);c.rect(0,H-8,W,8,fill=1,stroke=0)
        c.drawImage(PANDA,M,H-90,47,51,mask='auto',preserveAspectRatio=True,anchor='c')
        para('PANDA  /  LUCIDITÉ · POSTURE · ANCRAGE',M+60,H-34,CONTENT-60,8.5,font='InterBold',color=BLUE)
        para(title,M+60,H-49,CONTENT-60,25,leading=28,font='Bebas')
        para(subtitle,M+60,H-81,CONTENT-60,9,color=GRAY)
        line(M,H-110,RIGHT)
        c.setFillColor(GRAY);c.setFont('Inter',8);c.drawString(M,26,'Stéphane Vachet · Coach & préparateur mental')
        c.drawRightString(RIGHT,26,f'PANDA  |  {page} / 3');line(M,40,RIGHT)
        return H-128
    def tag(text,x,y): return para(text,x,y,CONTENT,9,font='InterBold',color=BLUE)
    def box(x,top,w,h,fill=PALE,stroke=LINE):
        c.setFillColor(fill);c.setStrokeColor(stroke);c.roundRect(x,top-h,w,h,12,fill=1,stroke=1)
    def bullet(text,x,y,w,size=10):
        c.setFillColor(GOLD);c.circle(x+3,y-6,2.2,fill=1,stroke=0)
        return para(text,x+13,y,w-13,size)
    # PAGE 1: the score remains a reflection aid, not a medical assessment.
    title='Ta situation actuelle'+(', '+prenom if prenom else '')
    y=header(1,'Bilan personnel PANDA','Prise de poste managériale · '+datetime.now(ZoneInfo('Europe/Paris')).strftime('%d/%m/%Y'))
    y=para(title,M,y,CONTENT,18,font='InterBold')-10
    box(M,y,CONTENT,62)
    para('REPÈRE MOYEN',M+16,y-10,195,9,font='InterBold',color=BLUE)
    para(f'{avg(scores)}/100',M+16,y-24,180,22,font='InterBold')
    needs=sum(v<75 for v in scores.values())
    para(f'{needs}/5 dimensions à examiner',M+210,y-15,CONTENT-225,12,font='InterBold')
    para('Le détail par dimension prime sur la moyenne.',M+210,y-34,CONTENT-225,9,color=GRAY)
    y-=75
    # Vector radar with fixed scale; labels & values are also in the five rows below.
    box(M,y,CONTENT,220,colors.white)
    cx=W/2;cy=y-109;r=77
    def pt(i,v):
        a=i*2*math.pi/5
        return(cx+r*v/100*math.sin(a),cy+r*v/100*math.cos(a))
    def polygon(vals,fill=None,stroke=LINE,width=.7):
        path=c.beginPath();coords=[pt(i,v) for i,v in enumerate(vals)];path.moveTo(*coords[0])
        for xy in coords[1:]:path.lineTo(*xy)
        path.close();c.setStrokeColor(stroke);c.setLineWidth(width)
        if fill:c.setFillColor(fill)
        c.drawPath(path,stroke=1,fill=bool(fill))
    polygon(list(scores.values()),colors.HexColor('#D5E4ED'),BLUE,0)
    for n in (25,50,75,100):polygon([n]*5)
    for i in range(5):c.setStrokeColor(LINE);c.line(cx,cy,*pt(i,100))
    polygon(list(scores.values()),None,BLUE,1.9)
    for i,v in enumerate(scores.values()):
        c.setFillColor(GOLD);c.setStrokeColor(colors.white);c.circle(*pt(i,v),3.7,fill=1,stroke=1)
    label_positions=[(cx-67,y-7,134),(cx+83,y-66,155),(cx+66,y-161,159),(cx-225,y-161,159),(cx-239,y-66,155)]
    for (a,(x,yy,ww)) in zip(AXES,label_positions):
        st=ParagraphStyle('radar',fontName='InterBold',fontSize=9,leading=12,alignment=1,textColor=INK)
        pp=Paragraph(escape(a[1])+'<br/>'+str(scores[a[0]]),st);_,hh=pp.wrap(ww,60);pp.drawOn(c,x,yy-hh)
    y-=233;y=tag('LES CINQ DIMENSIONS',M,y)-9
    for key,label,colour,*_ in AXES:
        n=scores[key];para(label,M,y,190,10,font='InterBold');para(classify(n),M,y-15,190,8,color=GRAY)
        c.setFillColor(LINE);c.roundRect(M+198,y-18,CONTENT-250,7,3.5,fill=1,stroke=0)
        c.setFillColor(colors.HexColor(colour));c.roundRect(M+198,y-18,(CONTENT-250)*n/100,7,3.5,fill=1,stroke=0)
        para(f'{n}/100',RIGHT-45,y-5,45,10,font='InterBold',color=BLUE);y-=32
    para('Repères pédagogiques : 25–49 point de vigilance ; 50–74 à consolider ; 75–100 ressource perçue. Les scores ne sont pas un pourcentage de compétence. Cet auto-diagnostic n’est ni une évaluation psychologique ni un diagnostic médical.',M,y-5,CONTENT,8.1,color=GRAY)
    c.showPage()
    # PAGE 2: action plan, all axes represented, equality kept.
    y=header(2,'De la lucidité à l’action','Choisir une action réaliste, puis l’ancrer progressivement')
    focus,description=priority(scores)
    box(M,y,CONTENT,106,WARM,colors.HexColor('#E8CEB7'))
    para('TON PREMIER PAS',M+14,y-12,CONTENT-28,9,font='InterBold',color=BLUE)
    yy=para(focus,M+14,y-28,CONTENT-28,15,font='InterBold')-4
    para(description,M+14,yy,CONTENT-28,10)
    y-=120
    y=tag('TES LEVIERS — DU SCORE LE PLUS BAS AU PLUS ÉLEVÉ',M,y)-9
    for a in sorted(AXES,key=lambda a:scores[a[0]]):
        n=scores[a[0]]
        yy=para(f'{a[1]} · {n}/100 · {classify(n)}',M,y,CONTENT,10,font='InterBold',color=BLUE)-3
        yy=para(a[3] if n<75 else a[4],M,yy,CONTENT,9.5)-8;line(M,yy,RIGHT);y=yy-10
    y=tag('UNE SEMAINE POUR EXPÉRIMENTER',M,y-1)-7
    plan=[
      ('J1','Choisis une action de 10 minutes et une dimension.'),
      ('J2','Note un fait observable : quand cela arrive-t-il ?'),
      ('J3','Identifie la contrainte et un appui possible.'),
      ('J4','Expérimente ton action dans une situation réelle.'),
      ('J5','Échange sur les moyens ou un arbitrage, si nécessaire.'),
      ('J6','Observe ce qui aide et ce qui te coûte de l’énergie.'),
      ('J7','Fais le bilan : garder, ajuster ou demander du soutien.')
    ]
    for day,action in plan:
        para(day,M,y,32,9,font='InterBold',color=BLUE)
        y=para(action,M+31,y,CONTENT-31,9.5)-5
    if y<54:raise RuntimeError('Débordement page 2')
    c.showPage()
    # PAGE 3: practical fill-by-hand action sheet.
    y=header(3,'Ancrer ton prochain pas','Une fiche de travail à conserver pour toi')
    y=para('Prépare un échange avec ta hiérarchie ou un soutien adapté.',M,y,CONTENT,12,font='InterBold')-12
    questions=[
      ('1. Mon intention','Quel résultat concret voudrai-je obtenir à la fin de la semaine ?'),
      ('2. Mon fait observable','Que se passe-t-il, dans quelle situation, avec quelles conséquences ?'),
      ('3. Mes ressources et mes besoins','Qu’est-ce qui m’aide déjà ? Quels moyens, clarifications ou arbitrages me manquent ?'),
      ('4. Ma prochaine action','Que vais-je faire, quand, avec qui ? Quelle preuve simple indiquera que j’ai avancé ?'),
      ('5. Mon bilan à J+7','Qu’ai-je appris ? Que vais-je conserver, ajuster ou demander ?')
    ]
    for h,q in questions:
        box(M,y,CONTENT,84,colors.white)
        para(h,M+12,y-10,CONTENT-24,11,font='InterBold',color=BLUE)
        para(q,M+12,y-29,CONTENT-24,9,color=GRAY)
        line(M+12,y-54,RIGHT-12);line(M+12,y-72,RIGHT-12);y-=95
    box(M,y,CONTENT,86,PALE)
    para('Préserve ton écologie personnelle',M+13,y-12,CONTENT-26,12,font='InterBold')
    para('Un plan d’action ne doit pas te demander de compenser seul une surcharge ou des moyens insuffisants. Si les difficultés sont importantes ou persistent, rapproche-toi de ta hiérarchie, des RH, d’un pair de confiance ou du service de prévention et de santé au travail.',M+13,y-31,CONTENT-26,9)
    y-=100
    para('Document personnel : conserve-le dans un endroit sûr. Tu restes libre de le partager ou non. Les résultats reflètent ton ressenti à un moment donné.',M,y,CONTENT,8.5,color=GRAY)
    c.showPage();c.save();return out.getvalue()
