import fs from 'node:fs'
import {execFileSync} from 'node:child_process'
const {morphs}=JSON.parse(fs.readFileSync('themes/shapes.json','utf8'))
for(let k=0;k<24;k++){
 const [a,b]=morphs[Math.floor(k/6)],t=(k%6)/6
 const cubics=a.map((p,i)=>p.map((v,j)=>v*(1-t)+b[i][j]*t))
 const path="M"+cubics[0].slice(0,2).join(" ")+cubics.map(c=>"C"+c.slice(2).join(" ")).join("")+"Z"
 fs.writeFileSync('.build/frame.svg','<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="-.06 -.06 1.12 1.12"><path fill="#fff" d="'+path+'"/></svg>')
 execFileSync('rsvg-convert',['-o','plymouth/frame-'+k+'.png','.build/frame.svg'],{stdio:'inherit'})
}
