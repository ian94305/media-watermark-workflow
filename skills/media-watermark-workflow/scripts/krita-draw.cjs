// Layered Krita MCP drawing: vector shapes, native brush paths and procedural dry media.
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {randomUUID, createHash} = require('node:crypto');
const check = (ok, why) => { if (!ok) throw Error(why); };
const hash = data => createHash('sha256').update(data).digest('hex');
async function draw(file) {
  check(file && /\.json$/i.test(file), 'Usage: node krita-draw.cjs <name.json>');
  const stem = path.resolve(file).slice(0, -5);
  const kra = stem+'.kra', png = stem+'.png', log = stem+'.mcp.json';
  for (const p of [kra,png,log]) check(!fs.existsSync(p), 'Choose a new version. Already exists: '+p);
  const source = fs.readFileSync(file);
  const {width,height,layers,transparent=false} = JSON.parse(source.toString('utf8').replace(/^\uFEFF/,''));
  check([width,height].every(x=>Number.isInteger(x)&&x>0&&x<=40000), 'Invalid canvas size');
  check(Array.isArray(layers) && layers.length && typeof transparent==='boolean', 'Expected layers and optional boolean transparent');
  const names = new Set();
  const art = layers.map(layer=>{
    const {name,body,strokes,dry,paper,seed,medium}=layer;
    check(medium===undefined || (medium==='soft-pencil' && (dry!==undefined || paper!==undefined)), 'Unknown or incompatible medium: '+name);
    check(typeof name==='string' && name.trim() && !names.has(name), 'Use distinct layer names');
    names.add(name);
    check([body,strokes,dry,paper].filter(x=>x!==undefined).length===1,'Choose one medium per layer: '+name);
    if(body===undefined) {
      check(Number.isInteger(seed??37),'Expected an integer grain seed');
      if(paper!==undefined) {
        check(!transparent && Number.isFinite(paper) && paper>0 && paper<=1,'Paper needs opaque artwork and strength in (0,1]');
      } else {
        const list=strokes??dry;
        check(Array.isArray(list) && list.length>0,'Empty strokes: '+name);
        for(const b of list)require('./dry-nib.cjs').checkStroke(b,width,height,strokes!==undefined);
      }
      if(!strokes)check(width*height<=16777216,'Split large dry media sheets into smaller canvases');
      return {name,strokes,dry,paper,seed,medium};
    }
    check(typeof body==='string' && body.trim() && !/<!|<\?|&|url\s*\(|\\|<(?!\/?(?:g|path|circle|ellipse|rect|line|polyline|polygon)\b)/i.test(body), 'Expected SVG geometry only: '+name);
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'" viewBox="0 0 '+width+' '+height+'">'+body+'</svg>';
    check(svg.length<=3000000, 'Split oversized layer: '+name);
    return {name,svg};
  });
  const exe = process.env.KRITA_MCP;
  check(exe && fs.existsSync(exe), 'Set KRITA_MCP to your MCP executable');
  const child = spawn(exe,[],{windowsHide:true,env:{...process.env,PYTHONIOENCODING:'utf-8'},stdio:['pipe','pipe','inherit']});
  const lines = createInterface({input:child.stdout,crlfDelay:Infinity})[Symbol.asyncIterator]();
  let id=0, failure;
  child.on('error',e=>{failure=e;});
  child.stdin.on('error',e=>{failure=e;});
  const send = msg=>child.stdin.write(JSON.stringify({jsonrpc:'2.0', ...msg})+'\n');
  async function rpc(method,params) {
    const timer=setTimeout(()=>child.kill(),125000);
    try {
      send({id:++id,method,params});
      for (;;) {
        const {value,done}=await lines.next();
        check(!done, failure?.message || 'Krita MCP disconnected or timed out');
        const reply=JSON.parse(value);
        if(reply.id===undefined) continue;
        check(reply.id===id && !reply.error,JSON.stringify(reply.error)||'Unexpected MCP reply');
        return reply.result;
      }
    } finally {clearTimeout(timer);}
  }
  async function call(name,args={}) {
    const result=await rpc('tools/call',{name,arguments:args});
    const msg=result.content?.[0]?.text;
    check(msg && !result.isError, name+' failed: '+msg);
    return JSON.parse(msg);
  }
  try {
    await rpc('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'media-watermark-workflow',version:'1'}});
    send({method:'notifications/initialized',params:{}});
    const tools=(await rpc('tools/list',{})).tools;
    const needed=new Set();
    for(const layer of art) {
      if(layer.svg)needed.add('add_vector_art');
      else {needed.add('create_layer');needed.add(layer.strokes?'draw_brush':'merge_layer_down');}
    }
    for(const name of needed)check(tools.some(t=>t.name===name),'Missing MCP tool: '+name);
    const status=await call('status');
    if(needed.has('draw_brush')){
      const {presets}=await call('list_brushes');
      for(const layer of art)for(const b of layer.strokes||[])check(presets.includes(b.preset),'Missing brush: '+b.preset);
    }
    const doc=await call('create_document',{name:path.basename(stem)+'-'+randomUUID(),width,height,resolution_dpi:72});
    const document=doc.session_id;
    check(document?.startsWith('session:'),'Missing document session');
    if(transparent) await call('set_layer',{document,layer:process.env.KRITA_BACKGROUND || 'Background',visible:false});
    const drawn=[];
    for(const layer of art) {
      const {name}=layer;
      if(layer.svg){
        const reply=await call('add_vector_art',{document,...layer});
        check(reply.shapes>0,'Empty layer: '+name);
        drawn.push({name,shapes:reply.shapes});
        continue;
      }
      const created=await call('create_layer',{document,name,type:'paintlayer'});
      check(created.created && created.layer.name===name,'Unexpected paint layer: '+name);
      if(layer.strokes){
        const presets={};
        for(const {points,size,preset,color,opacity=1} of layer.strokes) {
          const result=await call('draw_brush',{document,layer:name,mode:'path',size,preset,color,opacity,
            points:points.map(([x,y])=>({x,y,pressure:1}))});
          check(result.native && result.preset===preset && result.strokes===1,'Brush failed: '+name);
          presets[preset]=(presets[preset]||0)+1;
        }
        drawn.push({name,presets});
      } else {
        // The file layer is merged into a new paint layer immediately. The KRA is self-contained.
        const data=require('./dry-nib.cjs').raster(width,height,layer);
        const key='dry-'+randomUUID(),temp=stem+'.'+key+'.png';
        fs.writeFileSync(temp,data,{flag:'wx'});
        const link=await call('create_layer',{document,name:key,type:'filelayer',path:temp});
        check(link.file?.loaded && link.layer.name===key,'Pigment load failed: '+temp);
        const result=await call('merge_layer_down',{document,layer:key});
        check(result.layer?.type==='paintlayer' && result.layer.name===name,'Check embedded layer: '+name);
        fs.unlinkSync(temp);
        drawn.push({name,paper:layer.paper,dry:layer.dry?.length,seed:layer.seed??37,medium:layer.medium,pigmentSHA256:hash(data)});
      }
    }
    check((await call('save_document',{document,path:kra})).saved && fs.statSync(kra).size>0,'KRA save failed');
    check((await call('export_document',{document,path:png})).exported,'PNG export failed');
    const bytes=fs.readFileSync(png);
    check(bytes.toString('ascii',1,4)==='PNG' && bytes.readUInt32BE(16)===width && bytes.readUInt32BE(20)===height,'Unexpected PNG output');
    const receipt={krita:status.krita_version,plugin:status.plugin_version,width,height,transparent,layers:drawn,
      sha256:{source:hash(source),kra:hash(fs.readFileSync(kra)),png:hash(bytes)}};
    fs.writeFileSync(log,JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});
    console.log(kra,png,log);
    await call('close_document',{document});
  } finally { child.stdin.end(); }
}
draw(process.argv[2]).catch(e=>{console.error(e.message);process.exitCode=1;});
