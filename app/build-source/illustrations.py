from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance, ImageFont
import math, random, json, pathlib
import numpy as np
R=pathlib.Path(__file__).resolve().parent.parent; M=R/'media'; rows=json.loads((R/'bank.json').read_text()); W,H=640,360
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
def gradient(a,b):
 t=np.linspace(0,1,H)[:,None,None]; data=np.broadcast_to((np.array(a)[None,None,:]*(1-t)+np.array(b)[None,None,:]*t),(H,W,3)).astype('uint8').copy(); return Image.fromarray(data)
def photo(name):return ImageOps.fit(Image.open(M/name).convert('RGB'),(W,H),method=Image.Resampling.LANCZOS)
def landscape(kind,rng):
 palettes=[((52,82,106),(212,152,108)),((21,48,48),(122,158,126)),((35,70,107),(211,212,191)),((38,93,122),(210,171,113)),((32,35,52),(102,95,126)),((108,76,65),(231,171,99))]
 a,b=palettes[kind]; im=gradient(a,b); d=ImageDraw.Draw(im); d.ellipse((438,30,510,102),fill=(244,211,161));
 if kind==0:
  for k in range(3):
   x=-10; base=230+k*32; color=[(79,96,108),(48,64,82),(27,35,49)][k]
   while x<W:
    w=rng.randint(28,77); h=rng.randint(40,175); d.rectangle((x,base-h,x+w,base),fill=color)
    if k==2:
     for xx in range(x+8,x+w-3,11):
      for yy in range(base-h+11,base-8,15):
       if rng.random()>.48:d.rectangle((xx,yy,xx+4,yy+7),fill=(174,138,101))
    x+=w+rng.randint(3,9)
  d.polygon([(0,360),(255,235),(370,235),(640,360)],fill=(34,40,49));d.line((320,244,320,360),fill=(205,181,144),width=3)
 elif kind in (1,2):
  for k in range(4):
   y=115+k*49; pts=[(0,H)]+[(x,y+rng.randint(-38,35)) for x in range(-20,W+60,45)]+[(W,H)]; d.polygon(pts,fill=[(91,124,129),(60,91,99),(41,71,76),(23,46,50)][k]);
   if kind==1:
    for x in range(-20,W+30,18+k*3):
     yy=y+rng.randint(0,24); ht=30+k*17+rng.randint(0,30); d.polygon([(x-12,yy),(x,yy-ht),(x+12,yy)],fill=[(79,112,109),(52,81,72),(31,63,55),(15,40,39)][k]);
  if kind==2:
   d.polygon([(0,278),(98,166),(168,217),(285,55),(382,193),(439,116),(640,280),(640,360),(0,360)],fill=(64,92,106));d.polygon([(285,55),(339,130),(299,113),(282,139),(253,120),(229,144)],fill=(221,225,218)); d.polygon([(0,321),(185,262),(290,293),(456,253),(640,322),(640,360),(0,360)],fill=(34,60,69))
 elif kind==3:
  d.rectangle((0,182,W,H),fill=(26,89,115));
  for i in range(80):
   y=rng.randrange(186,H);x=rng.randrange(W);w=rng.randrange(10,100);d.line((x,y,min(W,x+w),y),fill=(rng.randrange(65,110),rng.randrange(119,168),rng.randrange(140,185)),width=1)
  d.polygon([(0,289),(130,274),(320,305),(480,301),(640,280),(640,360),(0,360)],fill=(162,127,94));d.line([(0,284),(130,269),(320,300),(480,296),(640,275)],fill=(208,219,216),width=4)
 elif kind==4:
  d.polygon([(0,0),(120,56),(120,280),(0,360)],fill=(27,29,40)); d.polygon([(640,0),(518,56),(518,280),(640,360)],fill=(42,40,55));d.rectangle((120,56,518,280),fill=(68,65,83));d.polygon([(0,360),(120,280),(518,280),(640,360)],fill=(49,49,62));d.ellipse((210,250,430,310),fill=(78,78,96));d.rectangle((294,145,346,265),fill=(132,117,148));
 else:
  for i in range(4):
   y=170+i*55; d.polygon([(0,H)]+[(x,y+int(24*math.sin(x/115+i))) for x in range(0,W+15,15)]+[(W,H)],fill=[(185,129,78),(157,95,61),(121,70,50),(92,55,46)][i]);
 return im
# Stylized, fully clothed human silhouettes with filled shapes rather than stick figures.
def person(im,x,y,scale=1,pose=0,col=(142,164,181),head=True):
 d=ImageDraw.Draw(im); P=lambda p:(int(x+p[0]*scale),int(y+p[1]*scale));
 def poly(points,c):d.polygon([P(p) for p in points],fill=c)
 def limb(points,width,c):
  p=[P(a) for a in points]; w=max(2,int(width*scale));d.line(p,fill=c,width=w,joint='curve');
  for a in p[1:]:d.ellipse((a[0]-w//2,a[1]-w//2,a[0]+w//2,a[1]+w//2),fill=c)
 dark=tuple(int(i*.56) for i in col); light=tuple(min(255,int(i*1.19)) for i in col)
 poses=[([(-22,-67),(-35,-24),(12,-31)],[(22,-67),(35,-24),(-12,-35)],[(-13,0),(-15,63),(-20,112)],[(13,0),(15,63),(20,112)]),([(-22,-67),(-45,-28),(-18,-5)],[(22,-67),(45,-28),(18,-5)],[(-13,0),(-20,60),(-23,112)],[(13,0),(20,60),(23,112)]),([(-22,-67),(-28,-22),(0,0)],[(22,-67),(28,-22),(40,0)],[(-13,0),(-5,49),(40,91)],[(13,0),(48,31),(48,91)]),([(-22,-67),(-26,-22),(-10,0)],[(22,-67),(34,-25),(36,0)],[(-13,0),(-35,55),(-7,64)],[(13,0),(39,48),(39,95)]),([(-22,-67),(-31,-20),(-27,3)],[(22,-67),(36,-29),(24,-10)],[(-13,0),(-16,60),(-16,112)],[(13,0),(18,62),(24,112)]),([(-22,-67),(-40,-111),(-39,-149)],[(22,-67),(40,-112),(39,-149)],[(-13,0),(-17,58),(-19,112)],[(13,0),(17,58),(19,112)]),([(-22,-67),(-31,-25),(-25,6)],[(22,-67),(31,-22),(26,6)],[(-13,0),(-28,61),(-30,112)],[(13,0),(31,60),(8,111)]),([(-22,-67),(-42,-25),(-54,-12)],[(22,-67),(48,-34),(61,-53)],[(-13,0),(-51,53),(-76,91)],[(13,0),(47,38),(68,86)]),([(-22,-67),(-40,-29),(-18,-6)],[(22,-67),(35,-38),(56,-62)],[(-13,0),(-48,55),(-62,105)],[(13,0),(40,45),(62,92)]),([(-22,-67),(-44,-47),(-56,-82)],[(22,-67),(43,-23),(51,-7)],[(-13,0),(-47,45),(-75,52)],[(13,0),(36,43),(69,79)])]
 a,b,l,r=poses[pose%len(poses)]; limb(l,20,dark);limb(r,21,col);poly([(-23,-74),(23,-74),(29,-50),(16,2),(-16,2),(-29,-50)],col);poly([(-23,-74),(-8,-69),(-5,-4),(-16,2),(-29,-50)],light);limb(a,13,dark);limb(b,13,col);
 if head:
  d.rounded_rectangle((*P((-14,-113)),*P((14,-78))),radius=int(10*scale),fill=(191,170,152));d.ellipse((*P((-15,-118)),*P((15,-98))),fill=(68,54,53));
 return im
def stage(rng,kind=0):
 im=gradient((19,27,42),(83,70,85));d=ImageDraw.Draw(im);d.polygon([(0,280),(640,280),(640,360),(0,360)],fill=(43,43,54));
 for i in range(12):
  x=rng.randrange(W);y=rng.randrange(40,250);rr=rng.randrange(4,18);d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=(93,78,108));
 return im.filter(ImageFilter.GaussianBlur(3))
def grade(im,mode):
 im=im.copy(); arr=np.asarray(im).astype(float); rgb=[(1.2,1,.77),(.8,.86,1.23),(1.05,.98,.92),(.66,.8,1.18),(1.13,1.07,1.1),(.52,.62,.78),(1,1,1)][mode%7]; arr=np.clip(arr*np.array(rgb),0,255).astype('uint8'); return Image.fromarray(arr)
def illustrated(r,i):
 cat=r['cat']; name=r['ru']; en=r['en'].lower();rng=random.Random(i+872); suffix=r['id'].split('-')[-1]; k=int(suffix) if suffix.isdigit() else i
 if cat=='Среда': return landscape(k%6,rng)
 if cat=='Свет':
  im=grade(photo('7-2.jpg'),k); 
  if k==5: im=ImageEnhance.Brightness(im).enhance(.25)
  return im
 if cat=='Стиль':
  im=photo(['9-3.jpg','9-0.jpg','water.jpg','9-0.jpg','7-0.jpg','9-4.jpg','7-3.jpg'][k%7]);
  if k==5:im=ImageOps.grayscale(im).convert('RGB');im=ImageEnhance.Contrast(im).enhance(1.6)
  elif k==3:
   im=im.resize((320,180)).resize((W,H));d=ImageDraw.Draw(im);[d.line((0,y,W,y),fill=(34,30,50),width=1) for y in range(0,H,4)]
  else:im=grade(im,k)
  return im
 if cat in ('Оптика','Композиция'):
  if cat=='Оптика' and k%6==4:
   im=photo('water.jpg'); return ImageOps.fit(im.crop((200,70,470,275)),(W,H))
  if cat=='Оптика': z=[1,1.25,1.55,2.1,2.8,1.1][k%6];
  else:z=[1,1.45,2.2,3.3,1.2,1,1.2][(k-82)%7]
  im=photo('7-2.jpg' if z>1.2 else '9-0.jpg');w=int(W/z);h=int(H/z);x=int((W-w)*.56);y=int((H-h)*.35);im=im.crop((x,y,x+w,y+h)).resize((W,H),Image.Resampling.LANCZOS)
  if cat=='Оптика' and k%6==5:
   d=ImageDraw.Draw(im);d.line((15,150,620,150),fill=(120,170,219),width=3);d.rectangle((0,0,W,34),fill=(12,13,20));d.rectangle((0,H-34,W,H),fill=(12,13,20))
  return im
 if cat in ('Позы','Действия','Жесты','Одежда','Эмоции'):
  if cat=='Эмоции':
   im=stage(rng);d=ImageDraw.Draw(im);d.ellipse((210,55,430,319),fill=(176,142,122));d.ellipse((205,25,435,142),fill=(53,45,50));d.ellipse((250,150,279,166),fill=(40,37,39));d.ellipse((360,150,389,166),fill=(40,37,39));m=k%6
   if m==0:d.arc((275,185,365,260),0,180,fill=(83,45,48),width=6)
   elif m in (2,5):d.ellipse((301,213,340,253),fill=(79,41,45))
   elif m in (1,3):d.arc((278,231,365,270),180,360,fill=(81,45,49),width=5)
   else:d.line((290,235,350,235),fill=(81,45,49),width=5)
   if m==3:d.line((243,128,285,141),fill=(48,38,40),width=7);d.line((352,141,395,128),fill=(48,38,40),width=7)
   return im
  im=stage(rng);pose=k%8 if cat=='Позы' else [8,9,5,4,5,7,0,0,3][k%9] if cat=='Действия' else [5,7,4,1,5,0][(k-89)%6] if cat=='Жесты' else 4
  color=[(82,114,139),(150,109,99),(111,133,121),(133,112,156),(79,91,113)][k%5];
  if cat=='Одежда':color=[(67,79,102),(128,101,83),(169,112,137),(79,132,153),(74,69,66)][(k-95)%5]
  return person(im,320,205,1.04,pose,color)
 if cat=='Камера':
  im=landscape(0,rng);d=ImageDraw.Draw(im);d.rectangle((24,24,616,336),outline=(205,202,218),width=2);x=320;y=190
  if k in (1,2,11):
   for inset in (90,150):d.rectangle((inset, inset//2, W-inset,H-inset//2),outline=(214,201,244),width=2)
  elif k in (3,4,5,6):
   if k==5:d.arc((100,75,540,310),15,325,fill=(222,206,255),width=4)
   elif k==4:d.line((320,300,320,70),fill=(222,206,255),width=4)
   else:d.line((100,180,540,180),fill=(222,206,255),width=4)
  return im
 if cat=='Эффекты':
  im=photo('7-0.jpg' if 'snow' in en else '7-3.jpg' if 'spark' in en else 'water.jpg');d=ImageDraw.Draw(im)
  if 'snow' in en or 'spark' in en:
   for _ in range(110):
    x=rng.randrange(W);y=rng.randrange(H);rr=rng.randint(1,4);d.ellipse((x,y,x+rr,y+rr),fill=(223,227,235) if 'snow' in en else (255,179,84))
  return im
 if cat=='Взаимодействие':return photo('9-0.jpg')
 if cat=='Тематика 18+':return grade(photo(['7-0.jpg','7-3.jpg','9-3.jpg','9-4.jpg'][k%4]),5 if k<2 else 0)
 if cat=='Сюжет':return landscape([0,0,1,4,4][(k-77)%5],rng)
 if cat=='Физика':return photo(['7-2.jpg','7-2.jpg','water.jpg','7-3.jpg','water.jpg'][(k-100)%5])
 return stage(rng)
for i,r in enumerate(rows):
 if r.get('poster'):continue
 im=illustrated(r,i);arr=np.asarray(im).astype(float);yy,xx=np.mgrid[0:H,0:W];v=1-.19*((xx-W/2)/(W/2))**2-.10*((yy-H/2)/(H/2))**2;noise=np.random.default_rng(i).normal(0,1.1,(H,W,1));arr=np.clip(arr*v[:,:,None]+noise,0,255).astype('uint8');im=Image.fromarray(arr);name='art-'+r['id']+'.jpg';im.save(M/name,quality=88,optimize=True);r['poster']='media/'+name;r['illustration']=True;r['mediaNote']='Иллюстративная обложка, не проверенный результат промпта. Для точного референса используйте поиск фото или собственный пример.'
(R/'bank.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));(R/'bank.js').write_text('const BASE_BANK = '+json.dumps(rows,ensure_ascii=False)+';\n')
print('images',len(list(M.glob('*.jpg'))),'cards',len(rows))
