"""Offscreen 290x380, report action, median and p95 render milliseconds."""
from pathlib import Path
import os,sys,time,statistics
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from Milk_Frog_Qt.art import Artwork
from PySide6.QtGui import QImage,QPainter
from PySide6.QtWidgets import QApplication
app=QApplication([])
art=Artwork()
im=QImage(290,380,QImage.Format_RGB32)
for action in ('idle','tilt','dance'):
 times=[]
 for i in range(230):
  t=i*(100 if action=='dance' else 7)
  start=time.perf_counter()
  im.fill(0x205548)
  with QPainter(im) as p:
   p.scale(.5,.5)
   art.render(p,action,t,t,0,(0,0),1,1)
  times.append((time.perf_counter()-start)*1000)
 print(action,statistics.median(times),sorted(times)[218])
