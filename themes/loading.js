// SPDX-License-Identifier: GPL-3.0-or-later
// Polar samples are matched once in the build, not in the frame callback.
const count=model.poses.Circle.length
const TAU=2*Math.PI
const rays=Array.from({length:count},(_,i)=>[Math.cos(i*TAU/count),Math.sin(i*TAU/count)])
const period=model.stepMs*model.cycle.length
function ease(t) { return t*t*t*(10+t*(6*t-15)) }
function at(ms) {
    const phase=(ms%period)/model.stepMs, i=Math.floor(phase), t=phase-i
    const k=ease(t), a=model.poses[model.cycle[i]], b=model.poses[model.cycle[(i+1)%model.cycle.length]]
    return {a,b,k,angle:TAU*model.turns*(phase+model.spinEase*(k-t))/model.cycle.length}
}
function trace(ctx,w,h,ms,rest,blend,color) {
    const frame=at(ms), base=model.poses[rest]
    const x=[], y=[]
    let xx=0, yy=0, mass=0, radius=0
    for(let i=0;i<count;i++){
        const r=base[i]+blend*(frame.a[i]+frame.k*(frame.b[i]-frame.a[i])-base[i])
        x.push(rays[i][0]*r)
        y.push(rays[i][1]*r)
        xx+=x[i]*r*r
        yy+=y[i]*r*r
        mass+=r*r
    }
    xx*=2/(3*mass)
    yy*=2/(3*mass)
    for(let i=0;i<count;i++){
        x[i]-=xx; y[i]-=yy
        radius=Math.max(radius,x[i]*x[i]+y[i]*y[i])
    }
    const scale=(Math.min(w,h)/2-1.5)/Math.sqrt(radius)
    ctx.clearRect(0,0,w,h)
    ctx.save()
    ctx.translate(w/2,h/2)
    ctx.rotate(frame.angle)
    ctx.scale(scale,scale)
    ctx.beginPath()
    ctx.moveTo(x[0],y[0])
    for(let i=0;i<count;i++){
        const j=(i+1)%count, p=(i+count-1)%count, n=(j+1)%count
        ctx.bezierCurveTo(x[i]+(x[j]-x[p])/6,y[i]+(y[j]-y[p])/6,
                          x[j]+(x[i]-x[n])/6,y[j]+(y[i]-y[n])/6,x[j],y[j])
    }
    ctx.closePath()
    ctx.fillStyle=color
    ctx.fill()
    ctx.restore()
}

function duration() { return period }
