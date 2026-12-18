"""Grade 7 Social Studies thumbnail following the researched Kenyan revision winners:
oversized stroked type, dark saturated background, exam-specific badges, and an explicit
practice-paper card. It deliberately avoids claiming a real KNEC paper."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W,H=1280,720
ANTON='assets/fonts/Anton-Regular.ttf'; OSWALD='assets/fonts/Oswald-Bold.ttf'
NAVY=(8,22,46); GREEN=(22,163,74); AMBER=(245,158,11); YELLOW=(255,215,0)
WHITE=(255,255,255); BLACK=(0,0,0); BLUE=(25,90,155)

def stroke_text(draw,pos,text,fnt,fill,stroke,sw):
 x,y=pos
 for dx in range(-sw,sw+1):
  for dy in range(-sw,sw+1):
   if dx*dx+dy*dy<=sw*sw: draw.text((x+dx,y+dy),text,font=fnt,fill=stroke)
 draw.text((x,y),text,font=fnt,fill=fill)

def rounded(draw,box,radius,fill,outline=None,width=1):
 draw.rounded_rectangle(box,radius=radius,fill=fill,outline=outline,width=width)

def build(out='data/final/grade7-social-thumbnail.png'):
 img=Image.new('RGB',(W,H),NAVY);px=img.load()
 for y in range(H):
  for x in range(W):
   t=x/W*.55+y/H*.45;px[x,y]=(int(7+8*t),int(20+42*t),int(42+72*t))
 overlay=Image.new('RGBA',(W,H),(0,0,0,0));od=ImageDraw.Draw(overlay)
 for x in range(0,W,72):od.line((x,0,x,H),fill=(55,160,230,24),width=1)
 for y in range(0,H,72):od.line((0,y,W,y),fill=(55,160,230,24),width=1)
 od.line((0,690,730,0),fill=(255,215,0,25),width=7)
 od.line((120,720,900,0),fill=(255,255,255,16),width=4)
 img=Image.alpha_composite(img.convert('RGBA'),overlay).convert('RGB');d=ImageDraw.Draw(img)
 f_grade=ImageFont.truetype(ANTON,98);f_soc=ImageFont.truetype(ANTON,105);f_full=ImageFont.truetype(ANTON,91);f_num=ImageFont.truetype(ANTON,88)
 x,y=40,70
 stroke_text(d,(x,y),'GRADE 7',f_grade,WHITE,BLACK,6)
 stroke_text(d,(x,y+108),'SOCIAL',f_soc,YELLOW,BLACK,7)
 stroke_text(d,(x,y+226),'STUDIES',f_soc,WHITE,BLACK,7)
 stroke_text(d,(x,y+345),'42 QUESTIONS',f_num,(80,225,125),BLACK,6)
 bf=ImageFont.truetype(OSWALD,33)
 badges=[('WITH ANSWERS',GREEN,WHITE),('END TERM 2',AMBER,NAVY),('PRACTICE PAPER',BLUE,WHITE)]
 bx,by=x,y+480
 for text,color,fg in badges:
  tw=d.textlength(text,font=bf);rounded(d,(bx,by,bx+tw+30,by+50),8,color)
  d.text((bx+15,by+8),text,font=bf,fill=fg);bx+=tw+30+11
 # Practice-paper card: original/recreated asset, not represented as a real paper.
 card=Image.new('RGBA',(520,620),(0,0,0,0));cd=ImageDraw.Draw(card)
 cd.rounded_rectangle((8,8,512,612),radius=18,fill=(248,248,242,255),outline=(255,210,55,255),width=6)
 cd.rectangle((8,8,512,72),fill=(13,45,84,255))
 hf=ImageFont.truetype(ANTON,32);sf=ImageFont.truetype(OSWALD,22);sf2=ImageFont.truetype(OSWALD,18)
 cd.text((32,23),'PRACTICE PAPER',font=hf,fill=WHITE)
 cd.text((32,92),'SOCIAL STUDIES',font=hf,fill=(10,35,66))
 cd.text((32,138),'GRADE 7  •  END TERM 2',font=sf,fill=(80,80,80))
 cd.line((32,174,488,174),fill=(20,55,95),width=3)
 # question lines
 for yy,ww in [(204,420),(232,380),(260,435),(288,340)]:cd.line((32,yy,32+ww,yy),fill=(125,125,125),width=3)
 cd.rounded_rectangle((32,318,120,354),radius=7,fill=(245,158,11,255))
 cd.text((45,326),'MAP Q21',font=sf2,fill=(8,24,48))
 mp=Image.open('data/g7social/media/kwea-area-map.png').convert('RGB')
 mp.thumbnail((440,210),Image.LANCZOS);card.paste(mp,(40,370))
 cd.rectangle((40,370,40+mp.width,370+mp.height),outline=(185,185,185),width=2)
 cd.text((40,590),'ORIGINAL RECREATED REVISION',font=sf2,fill=(105,105,105))
 shadow=Image.new('RGBA',(560,660),(0,0,0,0));sh=Image.new('RGBA',card.size,(0,0,0,135));shadow.paste(sh,(22,24));shadow=shadow.filter(ImageFilter.GaussianBlur(10))
 rot=card.rotate(-3,expand=True,resample=Image.BICUBIC);rotsh=shadow.rotate(-3,expand=True,resample=Image.BICUBIC)
 img=img.convert('RGBA');img.alpha_composite(rotsh,(696,34));img.alpha_composite(rot,(700,28));img=img.convert('RGB')
 img.save(out,quality=94)
 img.resize((320,180),Image.LANCZOS).save('data/g7social/thumbnail-legibility-320.png')
 print('saved',out)
if __name__=='__main__':build()
