// Optional raster brush for krita-draw. Generates only marks from point lists or blank paper.
// No image inputs. The same grain field is shared across separate passes of the pencil.
const {deflateSync,crc32}=require('node:zlib');
const clamp=x=>Math.max(0,Math.min(1,x));
function png(w,h,pixels) {
  function chunk(tag,buf) {
    const b=Buffer.alloc(buf.length+12);
    b.writeUInt32BE(buf.length);b.write(tag,4);buf.copy(b,8);
    b.writeUInt32BE(crc32(b.subarray(4,-4)),b.length-4);
    return b;
  }
  const head=Buffer.alloc(13);
  head.writeUInt32BE(w);head.writeUInt32BE(h,4);head[8]=8;head[9]=6;
  const rows=Buffer.alloc(h*(4*w+1));
  for(let y=0;y<h;y++)pixels.copy(rows,y*(4*w+1)+1,4*w*y,4*w*(y+1));
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',head),
    chunk('IDAT',deflateSync(rows,{level:3})),chunk('IEND',Buffer.alloc(0))]);
}
function random(x,y,s) {
  let u=Math.imul(x,0x159a55e5)^Math.imul(y,0x27d4eb2d)^s;
  u=Math.imul(u^(u>>>16),0x7feb352d);
  u=Math.imul(u^(u>>>15),0x846ca68b);
  return ((u^(u>>>16))>>>0)/4294967296;
}
function noise(x,y,s) {
  const i=Math.floor(x),j=Math.floor(y),u=x-i,v=y-j;
  return (random(i,j,s)*(1-u)+random(i+1,j,s)*u)*(1-v)
    +(random(i,j+1,s)*(1-u)+random(i+1,j+1,s)*u)*v;
}
function tooth(x,y,s) {
  const grain=.24*random(x,y,s)+.54*noise(.31*x-.23*y,.22*x+.34*y,s+3)
    +.22*noise(.18*x,.22*y,s+4);
  return clamp(.5+1.23*(grain-.5));
}
function checkStroke(b,w,h,native) {
  if(!b || !/^#[0-9a-f]{6}$/i.test(b.color) ||
     !Array.isArray(b.points) || b.points.length<2 ||
     !b.points.every(p=>Array.isArray(p) && p.length>=2 && p.length<=3 && p.every(Number.isFinite) &&
       p[0]>=0 && p[1]>=0 && p[0]<w && p[1]<h &&
       (p.length===2 || (!native && p[2]>0 && p[2]<=2048))) ||
     !(Number.isFinite(b.size)&&b.size>0&&b.size<=2048) ||
     ![b.opacity??1,b.dryness??.4].every(v=>Number.isFinite(v)&&v>=0&&v<=1) ||
     (native && (!b.preset || typeof b.preset!=='string'||b.points.length>128)))
    throw Error('Invalid stroke: '+JSON.stringify(b).slice(0,120));
}
function raster(w,h,layer) {
  const s=layer.seed??37, pixels=Buffer.alloc(4*w*h);
  const soft=layer.medium==='soft-pencil';
  if(layer.paper!==undefined) {
    for(let y=0;y<h;y++)for(let x=0;x<w;x++) {
      const i=4*(x+y*w);
      if(soft) {
        // Fine diagonal strokes follow a slowly changing hand angle. Light wax
        // catches on paper ridges and shows more clearly over darker pigment.
        const v=(.66*x+.75*y)+6*noise(x/93,y/90,s+19)+.65*noise(x/5,y/5,s+4);
        const u=.75*x-.66*y;
        const tooth1=noise(u/4.2,v/1.06,s+31);
        const tooth2=noise(u/10,v/2.3,s+32);
        const grain=random(x,y,s+33);
        const cross=noise((x+y)/2.5,(y-x)/1.8,s+56);
        const a=.34*tooth1+.18*tooth2+.24*grain+.24*cross-.5;
        const light=a>0;
        pixels[i]=light?255:141; pixels[i+1]=light?246:79; pixels[i+2]=light?222:36;
        pixels[i+3]=Math.round(255*clamp(layer.paper*(light?a*(1.1+7*a):-.69*a)));
        continue;
      }
      const f=tooth(x,y,s)-.52;
      const nap=noise((x+y)/4,(y-x)/1.9,s+27)-.5;
      const wash=noise(x/26,y/27,s+21)-.5;
      const fiber=noise((x-y)*.79,(x+y)*.52,s+54)-.5;
      const dark=.39*f+.29*nap+.08*wash+.39*fiber;
      const light=dark<0;
      pixels[i]=light?255:135;pixels[i+1]=light?252:66;pixels[i+2]=light?243:34;
      pixels[i+3]=Math.round(clamp(layer.paper*Math.abs(dark)*(light?1.43:.63))*255);
    }
  }else{
    const mask=new Float32Array(w*h);
    for(const [idx,b] of layer.dry.entries()){
      const touched=[], dry=b.dryness??.4,opacity=b.opacity??1;
      const color=Buffer.from(b.color.slice(1),'hex');
      for(let k=1;k<b.points.length;k++){
        const [ax,ay,aw=b.size]=b.points[k-1],[bx,by,bw=b.size]=b.points[k];
        const dx=bx-ax,dy=by-ay,dd=dx*dx+dy*dy||1,R=Math.max(aw,bw)*.65+3;
        const x0=Math.max(0,Math.floor(Math.min(ax,bx)-R)),x1=Math.min(w-1,Math.ceil(Math.max(ax,bx)+R));
        const y0=Math.max(0,Math.floor(Math.min(ay,by)-R)),y1=Math.min(h-1,Math.ceil(Math.max(ay,by)+R));
        for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++) {
          const X=x+.5-ax,Y=y+.5-ay,t=clamp((X*dx+Y*dy)/dd);
          const r=(aw+t*(bw-aw))/2;
          const dist=Math.hypot(X-t*dx,Y-t*dy);
          if(dist>r*1.25+2)continue;
          const g=tooth(x,y,s),f=noise(x/3,y/2,s+idx+97);
          let a;
          if (soft) {
            // Separate the soft edge from the broken graphite in the stroke.
            const edge=r-dist+(.5+dry)*(.55*(f-.5)+.38*(g-.5));
            const cover=clamp(.50+edge/(1.58+dry*.62));
            const pigment=clamp((g*.69+f*.31-.015-dry*.41)*6.6);
            a=cover*opacity*(.15+.85*pigment)*(.9+.1*f);
          } else {
            const edge=r-dist+(f-.5)*(1.3+dry*3.6)+(g-.5)*(.8+dry*3.2);
            const pigment=clamp((g*.76+f*.24-.04-dry*.35)*5.9);
            a=clamp(.76*edge+.52)*pigment*opacity*(.86+.14*f);
          }
          const i=x+y*w;
          if(a>mask[i]){if(mask[i]===0)touched.push(i);mask[i]=a;}
        }
      }
      for(const i of touched){
        const a=mask[i],j=4*i,old=pixels[j+3]/255*(1-a),total=a+old;
        for(let c=0;c<3;c++)pixels[j+c]=Math.round((color[c]*a+pixels[j+c]*old)/total);
        pixels[j+3]=Math.round(total*255);mask[i]=0;
      }
    }
  }
  return png(w,h,pixels);
}
module.exports={raster,checkStroke};
