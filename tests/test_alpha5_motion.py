"""Exercise the actual motion clock without GTK, a session bus or display."""
import cmath,json,math,sys,unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'apps'))
from motion import LoadingMotion

class Geometry(unittest.TestCase):
    def setUp(self):
        self.motion=LoadingMotion.load(root/'themes')
    def outline(self,t):
        pts,angle,r=self.motion.frame(t)
        return [z*cmath.rect(1/r,angle) for z in pts]
    def test_paths_and_spin(self):
        m=self.motion
        self.assertAlmostEqual(m.period,4.55)
        self.assertEqual(m.cycle,['Flower','Clover4Leaf','Oval','SoftBurst','Cookie9Sided','Pentagon','Pill'])
        prev_angle=-1
        for i in range(546):
            pts,angle,r=m.frame(i/120)
            self.assertGreater(angle,prev_angle)
            prev_angle=angle
            self.assertGreater(r,.8)
            self.assertEqual(len(pts),120)
            weights=[(z.conjugate()*w).imag for z,w in zip(pts,pts[1:]+pts[:1])]
            self.assertGreater(min(weights),0)
            area=sum(weights)/2/r**2
            self.assertGreater(area,1.38)
            self.assertLessEqual(area,math.pi)
            c=sum((z+w)*a for z,w,a in zip(pts,pts[1:]+pts[:1],weights))/(3*sum(weights))
            self.assertLess(abs(c)/r,.002)
    def test_loop_and_velocity(self):
        eps=.0001
        for i in range(8):
            t=i*self.motion.step
            prev,cur,nxt=[self.outline(s) for s in (t-eps,t,t+eps)]
            self.assertLess(max(abs(a-c) for a,c in zip(prev,nxt)),.001)
            self.assertLess(max(abs(a-2*b+c) for a,b,c in zip(prev,cur,nxt)),.00001)
        self.assertEqual(self.outline(0),self.outline(self.motion.period))
    def test_interpolated_geometry_and_reduced_motion(self):
        m=self.motion
        for i in range(len(m.cycle)):
            a,_,_=m.frame(i*m.step)
            b,_,_=m.frame((i+1)*m.step)
            middle,_,_=m.frame((i+.5)*m.step)
            self.assertGreater(sum(abs(x-y) for x,y in zip(a,middle)),.4)
            self.assertGreater(sum(abs(x-y) for x,y in zip(b,middle)),.4)
        for rest in m.poses:
            points,angle,r=m.frame(0,rest,0)
            self.assertEqual(angle,0)
            self.assertTrue(.98<r<1.02)
    def test_qml_uses_same_geometry(self):
        js=(root/'installer/branding/tensakios/Loading.js').read_text()
        packed=js.split('const model=',1)[1].split('\n',1)[0]
        self.assertEqual(json.loads(packed),json.loads((root/'themes/loading.json').read_text()))
