"""Run with python -m unittest discover -s tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]


class CollageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)
        self.samples = []
        for k, size in enumerate([(320,180),(120,180),(200,200),(180,120),(90,160)]):
            p = self.d / f'{k}.png'
            Image.new('RGB', size, (20,40*k,150)).save(p)
            self.samples.append(p)

    def render(self, name, files, size, *args):
        dest, plan = self.d/(name+'.png'), self.d/(name+'.json')
        subprocess.run([sys.executable, ROOT/'scripts/collage.py', *files,
                        '-o',dest,'--plan',plan,*args],check=True,timeout=30)
        panels = json.loads(plan.read_text())['panels']
        with Image.open(dest) as result:
            self.assertEqual(result.size,size)
            im = result.copy()
        original = [p['source'] for p in panels if p['kind']=='original']
        self.assertEqual(sorted(original),list(range(1,len(files)+1)))
        mask = Image.new('1',size)
        area = 0
        for panel in panels:
            x,y,w,h = panel['xywh']
            mask.paste(1,(x,y,x+w,y+h))
            area += w*h
        self.assertEqual(area,size[0]*size[1])
        self.assertGreater(mask.getextrema()[0],0)
        return im,panels

    def test_wide_and_square(self):
        self.render('wide',self.samples,(2562,1098),'--ratio','21:9')
        self.render('square',self.samples*2,(600,600),'--size','600x600','--ordered')

    def test_portrait_and_insert(self):
        original = self.samples[:1]
        im,panels = self.render('auto',original,(360,640),'--size','360x640')
        changed,_ = self.render('insert',original,(360,640),'--size','360x640',
                                '--insert','1.1',self.samples[1])
        self.assertEqual(len(panels),4)
        for p in panels:
            x,y,w,h = p['xywh']
            diff = ImageChops.difference(im,changed).crop((x,y,x+w,y+h))
            self.assertEqual(bool(diff.getbbox()),p['slot']=='1.1')

    def test_share(self):
        dest = self.d/'skill.zip'
        subprocess.run([sys.executable, ROOT/'scripts/share.py','-o',dest],check=True,timeout=15)
        with zipfile.ZipFile(dest) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'使用说明.txt','collage-2k/LICENSE',
                'collage-2k/SKILL.md','collage-2k/agents/openai.yaml',
                'collage-2k/scripts/share.py','collage-2k/scripts/collage.py'})
