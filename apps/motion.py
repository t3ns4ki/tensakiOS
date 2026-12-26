# SPDX-License-Identifier: GPL-3.0-or-later
"""One geometry and animation clock for the six GTK applications."""
import cmath
import json
from math import tau
from pathlib import Path

def ease(t):
    return t*t*t*(10+t*(6*t-15))


class LoadingMotion:
    def __init__(self,model):
        self.cycle=model['cycle']
        self.step=model['stepMs']/1000
        self.period=len(self.cycle)*self.step
        self.turns=model['turns']
        self.spin_ease=model['spinEase']
        self.poses=model['poses']
        count=len(self.poses['Circle'])
        self.rays=tuple(cmath.rect(1,i*tau/count) for i in range(count))

    @classmethod
    def load(cls,folder):
        return cls(json.loads((Path(folder)/'loading.json').read_text()))

    def frame(self,seconds,rest='Circle',blend=1.):
        phase=(seconds%self.period)/self.step
        i=int(phase)
        t=phase-i
        k=ease(t)
        n=len(self.cycle)
        a=self.poses[self.cycle[i%n]]
        b=self.poses[self.cycle[(i+1)%n]]
        base=self.poses[rest]
        angle=tau*self.turns*(phase+self.spin_ease*(k-t))/n
        # The cubic control points are linear combinations of corresponding
        # anchors. Interpolate first, then reconstruct the closed C1 path.
        points=[]
        moment=0j
        mass=0.
        for ray,u,v,r in zip(self.rays,a,b,base):
            radius=r+blend*(u+k*(v-u)-r)
            point=ray*radius
            points.append(point)
            weight=radius*radius
            moment+=point*weight
            mass+=weight
        center=moment*(2/(3*mass))
        points=[z-center for z in points]
        return points,angle,max(map(abs,points))

    def draw(self,ctx,w,h,seconds,rest,blend):
        points,angle,radius=self.frame(seconds,rest,blend)
        scale=(min(w,h)*.5-3)/radius
        ctx.save()
        ctx.translate(w/2,h/2)
        ctx.rotate(angle)
        ctx.scale(scale,scale)
        start=points[0]
        ctx.move_to(start.real,start.imag)
        points.extend(points[:2])
        prev=points[-3]
        for i in range(len(points)-2):
            a,b=points[i],points[i+1]
            c=a+(b-prev)/6
            d=b+(a-points[i+2])/6
            ctx.curve_to(c.real,c.imag,d.real,d.imag,b.real,b.imag)
            prev=a
        ctx.close_path()
        ctx.fill()
        ctx.restore()
