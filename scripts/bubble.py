"""python bubble.py photo.jpg '主人，你醒了吗？' out.mp4 [--voice A|B|C|D|E|F] [--place br|bl|tr|tl|auto]"""
import os,sys,math,shutil,wave,tempfile,subprocess,argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageFont,ImageDraw,ImageOps,ImageFilter
p=argparse.ArgumentParser(description=__doc__)
for key in ['image','text','output']:p.add_argument(key)
p.add_argument('--voice',choices=list('ABCDEF'))
p.add_argument('--style',choices=['talk','burst','cloud','heart','jelly','pillow'])
p.add_argument('--seed',type=int)
p.add_argument('--avoid',nargs=4,type=float,metavar=('LEFT','TOP','RIGHT','BOTTOM'))
p.add_argument('--place',choices=['auto','br','bl','tr','tl'],default='auto')
p.add_argument('--font',default=os.getenv('BUBBLE_FONT'))
a=p.parse_args()
ff=os.getenv('FFMPEG') or shutil.which('ffmpeg') or '/Applications/Douyin AR.app/Contents/Resources/BuiltinResource/ffmpeg/arm64/ffmpeg'
font=a.font or next((x for x in ['/System/Library/Fonts/Hiragino Sans GB.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','C:/Windows/Fonts/msyh.ttc'] if Path(x).exists()),None)
if not font:sys.exit('Specify a CJK font with --font')
base=ImageOps.exif_transpose(Image.open(a.image)).convert('RGB')
base.thumbnail((1920,1920))
W,H=[i-i%2 for i in base.size];base=base.crop((0,0,W,H))
import hashlib,random,secrets
styles=['talk','burst','cloud','heart','jelly','pillow']
def select(image):
 small=image.resize((64,64));rgb=np.asarray(small,dtype=float)/255
 brightness=rgb.mean();warm=rgb[:,:,0].mean()-rgb[:,:,2].mean()
 color=np.ptp(rgb,axis=2).mean();contrast=rgb.mean(2).std()
 seed=a.seed if a.seed is not None else secrets.randbits(32)
 rng=random.Random(str(seed)+hashlib.sha256(small.tobytes()).hexdigest())
 weights=[2.2,1+7*contrast+color,1+3*brightness,1+6*max(warm,0)+color,1+4*(1-brightness)+4*max(-warm,0),1+3*(1-color)]
 style=a.style or rng.choices(styles,weights)[0]
 vw=[3.6,1+2*brightness,1+3*color,1+3*contrast,1+3*(1-brightness),1+2*brightness]
 vw[styles.index(style)]+=2.6
 voice=a.voice or rng.choices(list('ABCDEF'),vw)[0]
 print('style=%s voice=%s seed=%d'%(style,voice,seed))
 return style,voice

def sculpt(kind,w,h,side):
 # Draw the silhouette pointing down-right, then orient it toward the image.
 pad=5;tail=round(h*.25);W=w+2*pad;H=h+tail+2*pad
 mask=Image.new('L',(W,H));d=ImageDraw.Draw(mask)
 def pt(x,y):return (pad+x*w,pad+y*h)
 def oval(x,y,rx,ry):
  d.ellipse([pt(x-rx,y-ry),pt(x+rx,y+ry)],fill=255)
 def smooth(pts,n=2):
  pts=np.array([pt(*p) for p in pts])
  for _ in range(n):
   nxt=np.roll(pts,-1,axis=0)
   pts=np.stack([.79*pts+.21*nxt,.21*pts+.79*nxt],1).reshape(-1,2)
  d.polygon(list(map(tuple,pts)),255)
 if kind=='burst':
  pts=[]
  for j in range(26):
   th=2*math.pi*j/26-.09
   r=(.51+.024*math.sin(j*7)) if j%2==0 else (.348+.018*math.sin(j*3))
   pts.append((.5+r*math.cos(th),.5+r*math.sin(th)))
  pts[4]=(.986,1.244);pts[3]=(.86,.735);pts[5]=(.645,.89)
  smooth(pts,2)
 elif kind=='cloud':
  for q in [(.26,.47,.239,.272),(.42,.29,.193,.244),(.65,.35,.288,.338),(.765,.678,.202,.228),(.436,.678,.238,.306),(.193,.705,.147,.19),(.53,.52,.32,.32)]:oval(*q)
  mask=mask.filter(ImageFilter.GaussianBlur(h*.024)).point(lambda i: min(255,max(0,(i-120)*8)))
  d=ImageDraw.Draw(mask)
  for x,y,r in [(.84,1.01,.082),(.937,1.158,.046)]:oval(x,y,r*h/w,r)
 elif kind=='heart':
  smooth([(.5,.16),(.35,0),(.1,.035),(0,.28),(.03,.61),(.5,1.12),(.97,.61),(1,.28),(.90,.035),(.65,0)],4)
 elif kind=='jelly':
  oval(.49,.50,.486,.49)
  smooth([(.59,.894),(.87,1.19),(.79,.74)])
 else:
  d.rounded_rectangle([pt(.018,.025),pt(.975,.975)],radius=h*.29,fill=255)
  smooth([(.58,.92),(.83,1.23),(.765,.88)])
 if side[1]=='r':mask=ImageOps.mirror(mask)
 if side[0]=='b' and kind!='heart':mask=ImageOps.flip(mask)
 mask=mask.filter(ImageFilter.GaussianBlur(max(.7,h*.005)))
 y,x=np.mgrid[:H,:W];x=x/W;y=y/H
 def blur(r):return np.asarray(mask.filter(ImageFilter.GaussianBlur(h*r)),float)/255
 rim=np.maximum(0,1-blur(.054));soft=1-blur(.124)
 shade=(rim*151+soft*43)*(.66+.55*y+.19*x)
 light=255-shade+6*np.exp(-((x-.34)**2+(y-.30)**2)/.09)
 tint={'heart':(0,48,29),'jelly':(53,17,0),'pillow':(19,30,0)}.get(kind,(0,0,0))
 data=light[:,:,None]-np.array(tint)*(1.13-.66*np.exp(-((x-.31)**2+(y-.31)**2)/.09))[:,:,None]
 if any(tint):
  data+=48*np.exp(-((x-.29)**2/.016+(y-.29)**2/.0028))[:,:,None]
 b=Image.fromarray(np.clip(data,0,255).astype('uint8'));b.putalpha(mask)
 return b,pad+(tail if side[0]=='b' and kind!='heart' else 0)

kind,a.voice=select(base)
size=max(8,round(min(H*.057,W*.065) if kind=='talk' else min(H*.054,W*.051)))
f=ImageFont.truetype(font,size)
lines=[]
for line in a.text.splitlines():
 s=''
 for c in line:
  if s and f.getlength(s+c)>min(W*(.70 if kind=='talk' else .484),10*size) and c not in '？！。，、…！,.?!':lines.append(s);s=''
  s+=c
 if s:lines.append(s)
if not lines:sys.exit('Enter a line of dialogue')
pages=[lines[i:i+2] for i in range(0,len(lines),2)]
sr=44100
def schedule(txt):
 t=.15;events=[];notes=[];n=0
 for c in txt:
  if c in '，。？！,.?!、…～~！ ':
   events.append((max(.05,t*.72+.004),c));t+=.145 if c in '，。,.、…' else 0
  else:
   notes.append((t,n));events.append((t*.72+.04,c));t+=.101;n+=1
 return events,notes,t+.82
def sound(notes,dur,txt):
 data=np.zeros(round(sr*dur));v=a.voice
 vowels=[[.48,1,.58,.09],[1,.84,.69,.14],[1,.34,.07,.03],[.94,1,.07,.03],[1,.86,.72,.15],[1,.17,.09,.17,.46,.32,.22]]
 for t,i in notes:
  last=i==len(notes)-1
  hz=[500,518,522,517,562,630][i%6]
  if last:hz=630 if txt.endswith(('？','?')) else 465
  length=(.101 if last else .088)*dict(A=1,B=1.13,C=.85,D=.88,E=1.16,F=1.07)[v]
  x=np.arange(round(sr*length))/sr;u=x/length
  freq=hz*dict(A=1,B=.84,C=1.17,D=1.25,E=.61,F=1.04)[v]*(1+.012*np.sin(2*np.pi*11*x)+(.038 if v=='A' else .13)*(u-.48))
  if v=='C':freq*=np.where(u<.36,.86,1.)
  ph=np.cumsum(freq)*2*np.pi/sr
  weights=vowels[i%6] if v=='A' else ([1,.36+.16*(i%2),.11,.04] if v=='B' else [1,.08,.41,.09,.16])
  z=sum(w*np.sin(k*ph+.65*k*k+(.85*np.sin(2*ph) if v=='C' else 0)) for k,w in enumerate(weights,1))
  if v=='D':
   # Bird-like double chirp.
   z=np.sin(ph+1.6*np.sin(9*u))+.31*np.sin(2*ph+.6)+.12*np.sin(4*ph)
   z*=.28+.72*np.sin(np.pi*2*u)**2
  elif v=='E':
   # Rounded low register with a resonant nasal vowel.
   z=np.sin(ph)+.58*np.sin(2*ph+.5)+(.26+.21*np.sin(6*u))*np.sin(3*ph)+.19*np.sin(5*ph)
   z*=.6+.4*np.cos(10*u)
  elif v=='F':
   # A liquid upward scoop, shimmer and quick decay.
   q=ph-9*np.sin(3.1*u)
   z=(np.sin(q)+.33*np.sin(2.03*q)+.14*np.sin(3.98*q))*np.exp(-1.95*u)
  env=np.minimum(1,u/.105)*np.minimum(1,(1-u)/.21)*(.89+.11*np.sin(9*u))
  z=z*env;z*=.123/np.sqrt(np.mean(z*z))
  start=round(t*sr);data[start:start+len(z)]+=z
 return data
def balloon(w,h,tail):
 # Smooth cubic silhouette with a broad, shallow crown and a curved tip.
 points=[];start=(.5,0)
 for end in [((.79,.018),(1,.19),(1,.56)),((1,.9),(.91,.97),(.57,.99)),((.53,.99),(.53,1.14),(.43,1+tail/h)),((.442,1.09),(.429,1),(.38,.99)),((.10,.98),(0,.94),(0,.56)),((0,.19),(.22,.02),(.5,0))]:
  for t in np.linspace(0,1,70):
   q=sum(np.array(pt)*coef for pt,coef in zip((start,*end),[(1-t)**3,3*(1-t)**2*t,3*(1-t)*t*t,t**3]))
   points.append(tuple(q*[w,h]))
  start=end[-1]
 m=Image.new('L',(w,h+tail+2));ImageDraw.Draw(m).polygon(points,255)
 y,x=np.mgrid[:m.height,:w];x=x/w;y=y/h
 light=204+33*np.exp(-((x-.18)**2/.11+(y-.24)**2/.15))-10*x+4*y
 light+=7*np.exp(-((x-.42)**2/.01+(y-1)**2/.05))
 edge=1-np.asarray(m.filter(ImageFilter.GaussianBlur(h*.064)))/255
 light+=edge*(17-34*y)
 im=Image.fromarray(np.clip(np.stack([light+2,light+2,light+6],2),0,255).astype('uint8'))
 im.putalpha(m.filter(ImageFilter.GaussianBlur(.85)))
 return im
def layout(rows):
 w=min(W-2,round(max(6.5*size,max(map(f.getlength,rows))+2.02*size)))
 h=round(size*(4.42+1.26*(len(rows)-1)));tail=round(.99*size)
 if kind!='talk':
  w=min(int(.91*W),round(max(5.7*size,max(map(f.getlength,rows))*1.39+2.05*size)))
  h=round(size*((6.10 if kind in ['burst','cloud','heart'] else 4.12)+1.34*(len(rows)-1)))
  b,_=sculpt(kind,w,h,'tl')
 else:b=balloon(w,h,tail)
 mx=round(.024*W);my=round((.135 if kind=='talk' else .073)*H)
 def xy(key):return (max(0,W-w-mx) if key[1]=='r' else mx,max(0,H-b.height-my) if key[0]=='b' else my)
 def cost(key):
  x,y=xy(key);part=base.crop((x,y,x+w,y+b.height)).convert('L').resize((96,48))
  penalty=0
  if a.avoid:
   l,t,r,bt=a.avoid
   penalty=5000*max(0,min(x+w,r*W)-max(x,l*W))*max(0,min(y+b.height,bt*H)-max(y,t*H))/(w*b.height)
  return penalty+np.array(part.filter(ImageFilter.FIND_EDGES))[1:-1,1:-1].mean()+.24*np.asarray(part).std()+(.8 if key[0]=="t" else 0)
 key=min(['br','bl','tr','tl'],key=cost) if a.place=='auto' else a.place
 x,y=xy(key)
 if kind!='talk':
  b,off=sculpt(kind,w,h,key)
  return b,x,y,h,off
 if key[1]=='l':b=ImageOps.mirror(b)
 if key[0]=='t':b=ImageOps.flip(b)
 return b,x,y,h,tail if key[0]=='t' else 0
fps=30;tracks=[];shots=[]
for rows in pages:
 txt=''.join(rows);events,notes,dur=schedule(txt);count=round(dur*fps)
 tracks.append(sound(notes,count/fps,txt));shots.append((rows,events,count,layout(rows)))
with tempfile.TemporaryDirectory() as tmp:
 wav=tmp+'/speech.wav'
 with wave.open(wav,'wb') as out:
  out.setparams((1,2,sr,0,'NONE','NONE'));out.writeframes((np.clip(np.concatenate(tracks),-.95,.95)*32767).astype('<i2').tobytes())
 cmd=[ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-i',wav,'-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',a.output]
 with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
  for rows,events,count,(bubble,x,y,h,offset) in shots:
   for frame in range(count):
    t=frame/fps;num=sum(tm<=t for tm,c in events)
    im=base.copy();b=bubble.copy();d=ImageDraw.Draw(b)
    for j,row in enumerate(rows):
     s=row[:max(0,num)];num-=len(row)
     if s:d.text((b.width/2,offset+h*.507+(j-(len(rows)-1)/2)*size*1.23),s,font=f,anchor='mm',fill=(8,8,10,255),stroke_width=round(size*.009),stroke_fill=(8,8,10,255))
    im.paste(b,(x,y+round(size*.104*math.sin(t*6.8))),b);proc.stdin.write(im.tobytes())
  proc.stdin.close()
  if proc.wait():sys.exit('Encoding failed')
