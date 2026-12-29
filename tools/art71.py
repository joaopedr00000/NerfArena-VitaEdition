from pathlib import Path
import cv2 as cv,numpy as np
base=Path(__file__).resolve().parents[1]
v=cv.VideoCapture(str(base.parent/'arena blast.mp4'))
def frames(start,count):
    v.set(1,start)
    return [v.read()[1] for _ in range(count)]
def mask(i):
    a=np.zeros((128,128),'uint8')
    def p(x,y):return (round(64+4*x),round(64+4*y))
    def line(x,y,u,v):cv.line(a,p(x,y),p(u,v),228,3,cv.LINE_AA)
    def circle(x,y,r):cv.circle(a,p(x,y),round(4*r),230,3,cv.LINE_AA)
    if i in (0,6):
        for s in [-1,1]:
            for x in [3,7]:
                line(s*x,0,s*(x+1),0)
                if not i:line(0,s*x,0,s*(x+1))
        if i:line(0,-6,0,6)
        else:circle(0,0,.45)
    elif i in (1,2):
        for angle in np.arange(5 if i==1 else 10)*2*np.pi/(5 if i==1 else 10):
            r=7 if i==1 else 8
            circle(r*np.sin(angle),-r*np.cos(angle),3.4 if i==1 else 2.3)
        circle(0,0,.5)
    elif i==3:
        line(-9,-8,9,-8);line(0,-9,0,9)
        for y in (-4,0,4,8):line(-3,y,3,y)
    elif i==4:
        circle(-8,0,4);circle(8,0,4);line(-4,0,4,0);line(0,-4,0,4)
    elif i==5:
        for x,y in [(0,-5),(-5,4),(5,4)]:
            cv.circle(a,p(x,y),22,225,-1)
        a-=cv.erode(a,np.ones((5,5),'uint8'))
        for x,y in [(0,-5),(-5,4),(5,4)]:circle(x,y,.6)
    elif i==7:
        for x in [-8,0,8]:line(x,-8,x,8);line(-8,x,8,x)
    else:circle(0,0,10)
    return cv.resize(a,(32,32),interpolation=cv.INTER_AREA)
aims=[mask(i) for i in range(9)]
gates=[]
for f in frames(8694,16)[::2]:
    a=f[47:229,269:437].copy()
    a[125:152,44:70]=a[125:152,98:124][:,::-1]
    a[169:,142:]=a[169:,:26][:,::-1]
    a=cv.resize(a,(64,128),interpolation=cv.INTER_AREA)
    y,x=np.mgrid[-1:1:128j,-1:1:64j]
    fade=np.minimum(1,(1-abs(y))*9)*np.minimum(1,(1-abs(x))*24)
    gates.append((np.maximum(a.astype(float)-[40,18,5],0)*fade[:,:,None]).astype('uint8'))
(base.parent/'fx71.png').write_bytes(cv.imencode('.png',cv.resize(np.vstack([np.hstack(gates),cv.cvtColor(np.hstack(aims+[aims[0]*0]*7),cv.COLOR_GRAY2BGR)]),None,fx=2,fy=2,interpolation=0))[1].tobytes())
with (base/'tools/Art71.h').open('w') as out:
    for name,pixels in [('aim',np.stack(aims)),('gate',np.stack(gates)[:,:,:,::-1])]:
        print('static constexpr unsigned char '+name+'71[] = {',file=out)
        for row in pixels.reshape(-1,32):
            print(','.join(map(str,row))+',',file=out)
        print('};',file=out)
