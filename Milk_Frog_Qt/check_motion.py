"""Check face opacity, pupil tracking and pose transitions on a dark background."""
from math import radians, sin, cos
from art import Artwork, HERE, QColor, QImage, QPainter, Qt

art=Artwork()
out=HERE.parent/'output/frog-qt-compare'
out.mkdir(parents=True,exist_ok=True)
sheet=QImage(1160,608,QImage.Format_ARGB32_Premultiplied)
sheet.fill(QColor('#18191a'))
for seat in (0,1):
    for opening in (0,.5,1):
        frame=art.compose(seat,opening,(7,-6),'idle',0)
        assert bytes(frame.constBits())[3::4]==bytes(art.bodies[seat].constBits())[3::4]

for i,(seat,d) in enumerate([(0,0),(0,-1),(0,1),(1,-1),(1,1)]+[(s/4,0) for s in range(5)]):
    frame=art.canvas()
    with QPainter(frame) as p:
        art.render(p,'tilt',370,0,seat,(0,0),d,1)
    with QPainter(sheet) as p:
        p.translate(i%5*232,i//5*304)
        p.scale(.4,.4)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(0,0,frame)
    if seat in (0,1):
        angle=radians(12*d)
        neck=345+32*seat
        for sign in (-1,1):
            x=sign*95*(1-.112*seat)
            y=202+48*seat-neck
            cx=290+x*cos(angle)-y*sin(angle)
            cy=neck+x*sin(angle)+y*cos(angle)
            points=[(a,b) for a in range(round(cx)-35,round(cx)+36)
                    for b in range(round(cy)-35,round(cy)+36)
                    if frame.pixelColor(a,b).red()<60 and frame.pixelColor(a,b).alpha()>240]
            assert len(points)>900
            for coords,center in zip(zip(*points),(cx,cy)):
                assert abs(sum(coords)/len(coords)-center)<3
assert sheet.save(str(out/'motion.png'))
print('Face silhouette, tilt pupil centers and posture rendering passed')

# Both sides must take the lead, with the entire silhouette inside the window.
for size in (50,75,100,125,150):
    poses=[]
    for t in range(160,1160,40):
        frame=QImage(round(size*2.32),round(size*3.04),QImage.Format_ARGB32_Premultiplied)
        frame.fill(Qt.transparent)
        with QPainter(frame) as p:
            p.scale(frame.width()/580,frame.height()/760)
            poses.append(art.render(p,'carry',t,t,0,(0,0),1,1)[-4:])
        alpha=bytes(frame.constBits())[3::4]
        w=frame.width()
        assert not any(alpha[:w]+alpha[-w:]+alpha[::w]+alpha[w-1::w])
    for i in (0,2):
        delta=[v[i]-v[i+1] for v in poses]
        assert min(delta)<-.5 and max(delta)>.5
print('Alternating hand and foot strokes and window bounds passed')
