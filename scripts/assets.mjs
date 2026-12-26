// Build vector and raster assets directly from the supplied white SVG paths.
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
const dir='branding/originals/'
const getPaths=(file,count)=>{
  const source=fs.readFileSync(dir+file,'utf8')
  const paths=Array.from(source.matchAll(/<path fill="#ffffff" d="([MmlLhHvVqQtTsScCzZaA0-9. ,+-]+)"\s*\/>/g),m=>'<path d="'+m[1]+'"/>')
  if(paths.length!==count) throw Error('Unexpected number of white paths in '+file)
  return paths.join('\n')
}
const shapes={
  logo:[115,115,1498,346,getPaths('1797578047142.svg',14)],
  symbol:[48,28,190,217,getPaths(fs.readdirSync(dir).find(f=>f.startsWith('Screenshot_')&&f.endsWith('.svg')),2)]
}
const write=(f,s)=>fs.writeFileSync(f,s+'\n')
fs.mkdirSync(".build",{recursive:true})
const paint=(f,str,width)=>{const input=".build/vector-"+process.pid+".svg";write(input,str);execFileSync("rsvg-convert",["-w",String(width),"-o",f,input],{stdio:"inherit"});fs.unlinkSync(input)}
const svg=(width,height,content,viewBox='0 0 '+width+' '+height)=>'<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'" viewBox="'+viewBox+'">\n'+content+'\n</svg>'
for(const [key,[x,y,w,h,d]] of Object.entries(shapes)){
 for(const [tone,fill] of [['white','#ffffff'],['black','#000000']]){
  const name='branding/'+key+'-'+tone
  const asset=svg(w,h,'<g fill="'+fill+'">\n'+d+'\n</g>',[x,y,w,h].join(' '))
  write(name+'.svg',asset)
  for(const size of (key==='symbol'?[16,24,32,48,64,96,128,192,256,512,1024]:[256,384,512,768,1024,1536])){
    const variant=key==='symbol'?svg(220,220,'<g fill="'+fill+'">'+d+'</g>','33 27 220 220'):asset
    paint(name+'-'+size+'.png',variant,size)
  }
 }
}
function wallpaper(kind,W,H) {
 const [x,y,w,h,d]=shapes[kind==='symbol'?'symbol':'logo']
 const invert=kind==='light', scale=kind==='symbol'?0.30*H/h:0.35*W/w
 const mark='<g fill="'+(invert?'#000000':'#ffffff')+'" transform="translate('+(W/2-scale*(x+w/2))+' '+(H/2-scale*(y+h/2))+') scale('+scale+')">'+d+'</g>'
 return svg(W,H,'<rect width="100%" height="100%" fill="'+(invert?'#ffffff':'#000000')+'"/>'+(kind==='black'?'':mark))
}
for(const [size,W,H] of [['hd',1280,720],['fhd',1920,1080],['qhd',2560,1440],['4k',3840,2160],['ultrawide',3440,1440]]){
 for(const style of ['main','symbol','light','black']){
   paint('wallpapers/'+style+'-'+size+'.png',wallpaper(style,W,H),W)
 }
}
paint('archiso/syslinux/splash.png',wallpaper('main',640,480),640)
