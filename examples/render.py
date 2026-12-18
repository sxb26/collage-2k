"""Render an original, deterministic landscape fixture, then run the CLI."""
from pathlib import Path
import random
import subprocess
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(sys.argv[1])
BASE.mkdir(parents=True, exist_ok=True)
source = BASE / 'harbor.png'
if source.exists():
    raise SystemExit("Choose an empty folder")

rng = random.Random(2026)
im = Image.new('RGB', (2560,1440))
pen = ImageDraw.Draw(im)
ink = '#112f40'
cream = '#fff0c8'
red = '#e45335'
for y in range(1440):
    start,end,t = ((235,119,82),(255,213,137),y/900) if y<900 else ((57,147,149),(16,70,91),(y-900)/540)
    pen.line((0,y,2560,y),fill=tuple(round(a+(b-a)*t) for a,b in zip(start,end)))
pen.ellipse((1420,222,1960,762),fill='#ffefaf')
for x,y,w in [(200,464,544),(1010,332,434),(1780,562,520),(1880,610,370),(582,508,287)]:
    pen.polygon([(x,y),(x+w,y),(x+w*.2,y-10)],'#ffe7b3')
for i, shade in enumerate(('#dd8561','#b16a58','#6f6261','#375465')):
    points = [(0,935)]
    for x in range(-100,2700,110):
        y = 782+52*i - (abs(x-1600)/1700)*340 + rng.randint(-70,70)
        points.append((x,y))
    pen.polygon(points+[(2600,935)],shade)
for i in range(1200):
    x,y = rng.randrange(2560),rng.randrange(930,1440)
    w = rng.randrange(12,126)
    color = rng.choice(['#318183','#6aaba1','#206776','#388489'])
    if abs(x-1660) < rng.uniform(30,300):
        color = rng.choice(['#eca063','#ffdc97','#ffedac'])
    pen.line((x,y,x+w,y),color,rng.randrange(1,6))
pen.polygon([(0,780),(200,762),(550,820),(615,900),(760,940),(865,1052),(1050,1090),(0,1090)],ink)
pen.polygon([(0,780),(200,762),(550,820),(610,890),(490,834),(360,920)],'#255161')
pen.polygon([(324,839),(374,370),(502,370),(562,859)],cream)
pen.polygon([(360,505),(516,505),(530,620),(348,620)],red)
pen.polygon([(444,370),(502,370),(562,859),(481,856)],'#ce7350')
pen.rectangle((340,341,535,385),ink)
pen.rectangle((367,239,509,340),ink)
pen.rectangle((385,251,491,330),'#ffc964')
pen.rectangle((430,247,443,340),ink)
pen.polygon([(337,242),(438,162),(537,242)],red)
pen.line((437,138,437,170),ink,8)
for y in (427,680,749):
    pen.rectangle((403,y,426,y+45),ink)
for x,y,s in [(2080,1170,1.2),(1260,988,.43)]:
    def shape(points,fill):
        pen.polygon([(x+u*s,y+v*s) for u,v in points],fill)
    shape([(-160,-30),(155,-30),(121,4),(-119,4)],ink)
    shape([(0,-435),(0,-43),(-171,-43)],cream)
    shape([(12,-328),(151,-49),(12,-49)],'#ffb361')
    shape([(-4,-418),(-64,-400),(-4,-388)],red)
    pen.line((x,y-456*s,x,y-15*s),ink,max(2,int(s*6)))
for x,y,s in [(965,206,54),(1048,143,33),(1128,248,22),(1988,337,29),(2094,284,53)]:
    pen.polygon([(x-s,y-15),(x,y-4),(x+s,y-19),(x,y+10)],ink)
im.save(source)
for name,ratio,opts in [
    ('portrait','9:16',['--focus','1.1','.17','.36','--zoom','1.1','1.4',
                       '--focus','1.2','.81','.65','--zoom','1.2','1.85',
                       '--focus','1.3','.66','.41','--zoom','1.3','2']),
    ('wide','21:9',['--focus','1.1','.17','.34','--focus','1.2','.81','.66'])
]:
    subprocess.run([sys.executable,ROOT/'scripts/collage.py',source,'--ratio',ratio,
                    *opts,'-o',BASE/(name+'.png')],check=True,timeout=30)
