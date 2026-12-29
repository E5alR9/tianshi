const status=document.getElementById('status'),canvas=document.querySelector('canvas');
const qs=new URLSearchParams(location.search),w=Number(qs.get('w')||960),h=Math.round(w*9/16);
canvas.width=w;canvas.height=h;
let frame=0,reflection=1,angle=-.60;let busy=false, device,adapter,compute,render,bind,display,params,ctx;
const buffer=(data,usage)=>{let b=device.createBuffer({size:data.byteLength,usage:usage|GPUBufferUsage.COPY_DST});device.queue.writeBuffer(b,0,data);return b};
async function init(){
 if(!navigator.gpu)throw Error('navigator.gpu unavailable / insecure context'); adapter=await navigator.gpu.requestAdapter({powerPreference:'high-performance'});if(!adapter)throw Error("No WebGPU adapter");
 device=await adapter.requestDevice();device.addEventListener('uncapturederror',e=>{console.error(e.error.message);window.gpuError=e.error.message});
 const source=await (await fetch('trace.wgsl')).text();const module=device.createShaderModule({code:source});const msgs=(await module.getCompilationInfo()).messages;if(msgs.length)console.log(msgs.map(m=>m.message));if(msgs.some(m=>m.type==='error'))throw Error(msgs.map(m=>m.message).join('\n'));
 const meshName=qs.get('mesh')==='medium'?'medium':'full'; const compressed=await fetch(meshName+'.bin.gz');if(!compressed.ok)throw Error('Geometry download failed: '+compressed.status);const geometry=await new Response(compressed.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();const header=new Uint32Array(geometry,0,2);
 const node=buffer(new Uint8Array(geometry,8,header[0]*32),GPUBufferUsage.STORAGE);
 const tri=buffer(new Uint8Array(geometry,8+header[0]*32,header[1]*96),GPUBufferUsage.STORAGE);
 const pixels=device.createBuffer({size:w*h*16,usage:GPUBufferUsage.STORAGE});
 params=device.createBuffer({size:48,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
 compute=await device.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'main'}});
 bind=device.createBindGroup({layout:compute.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:node}},{binding:1,resource:{buffer:tri}},{binding:2,resource:{buffer:pixels}},{binding:3,resource:{buffer:params}}]});
 ctx=canvas.getContext('webgpu');const format=navigator.gpu.getPreferredCanvasFormat();ctx.configure({device,format,alphaMode:'opaque'});
 const dm=device.createShaderModule({code:`@group(0) @binding(0) var<storage,read> pixels:array<vec4f>;
 @vertex fn v(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{var p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));return vec4f(p[i],0,1);}
 @fragment fn f(@builtin(position) pos:vec4f)->@location(0) vec4f{let c=pixels[u32(pos.y)*${w}u+u32(pos.x)].rgb*.82;let tonemap=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),vec3f(0),vec3f(1));return vec4f(pow(tonemap,vec3f(1./2.2)),1);}`});
 render=await device.createRenderPipelineAsync({layout:'auto',vertex:{module:dm,entryPoint:'v'},fragment:{module:dm,entryPoint:'f',targets:[{format}]},primitive:{topology:'triangle-list'}});
 display=device.createBindGroup({layout:render.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:pixels}}]});
 window.info={adapter:{vendor:adapter.info.vendor,architecture:adapter.info.architecture,device:adapter.info.device,description:adapter.info.description,isFallbackAdapter:adapter.info.isFallbackAdapter},triangles:header[1],nodes:header[0],resolution:[w,h]};
 status.textContent=JSON.stringify(window.info);window.ready=true;
}
async function sample(){
 const bytes=new ArrayBuffer(48),u=new Uint32Array(bytes),f=new Float32Array(bytes);u.set([w,h,frame,reflection]);f.set([Math.sin(angle)*5.7,-Math.cos(angle)*5.7,1.8,0,0,0,.65,0],4);device.queue.writeBuffer(params,0,bytes);
 const t=performance.now();const e=device.createCommandEncoder();let p=e.beginComputePass();p.setPipeline(compute);p.setBindGroup(0,bind);p.dispatchWorkgroups(Math.ceil(w/8),Math.ceil(h/8));p.end();
 let r=e.beginRenderPass({colorAttachments:[{view:ctx.getCurrentTexture().createView(),loadOp:'clear',storeOp:'store',clearValue:{r:0,g:0,b:0,a:1}}]});r.setPipeline(render);r.setBindGroup(0,display);r.draw(3);r.end();device.queue.submit([e.finish()]);await device.queue.onSubmittedWorkDone();frame++;return performance.now()-t;
}
window.run=async(n=1)=>{if(busy)return;busy=true;let times=[];progress.max=frame+n;try{for(let i=0;i<n;i++){if(cancel)break;window.lastMs=await sample();times.push(window.lastMs);updateHUD();await new Promise(r=>setTimeout(r,0));}window.result={...window.info,frame,reflection,times,medianMs:[...times].sort((a,b)=>a-b)[Math.floor(times.length/2)]};status.textContent=JSON.stringify(window.result,null,2);}catch(e){failure(e);throw e;}finally{busy=false;}};
window.toggle=async(n=16)=>{if(busy)return;reflection=1-reflection;frame=0;await window.run(n)};window.orbit=async()=>{if(busy)return;angle+=.65;frame=0;await window.run(16)};

const el=id=>document.getElementById(id);
const hud=el('hud'),progress=el('progress');
const failure=(e)=>{window.failure=e.message||String(e);el('error').style.display='flex';el('error').textContent='無法啟動 WebGPU 光線追蹤。請使用支援 WebGPU 的新版瀏覽器，啟用硬體加速，並確認記憶體足夠。技術原因：'+window.failure;hud.textContent='不支援 / 啟動失敗';status.textContent=e.stack||String(e);console.error(e)};
const controls=['resolution','samples','mesh','on','off','left','right','again','stop'];
controls.forEach(id=>el(id).disabled=true);
el('resolution').value=String(w);el('mesh').value=qs.get('mesh')==='medium'?'medium':'full';
el('samples').value=qs.get('spp')||'64';
let cancel=false;
function reflectButtons(){el('on').classList.toggle('active',reflection===1);el('off').classList.toggle('active',reflection===0)}
function updateHUD(){hud.textContent=[w+' × '+h,frame+' SPP',reflection?'反射 ON':'反射 OFF',window.lastMs?window.lastMs.toFixed(1)+' ms/樣本':''].filter(Boolean).join('  •  ');progress.value=frame;}
async function stopRendering(){cancel=true;while(busy)await new Promise(r=>setTimeout(r,16));cancel=false}
async function restart(options={}){await stopRendering();if('reflection' in options)reflection=options.reflection;if('angle' in options)angle=options.angle;frame=0;reflectButtons();await window.run(Number(el('samples').value));}
function reload(){const p=new URLSearchParams(location.search);p.set('w',el('resolution').value);p.set('mesh',el('mesh').value);p.set('spp',el('samples').value);p.delete('manual');location.search=p}
el('resolution').onchange=reload;el('mesh').onchange=reload;el('samples').onchange=()=>restart();
el('on').onclick=()=>restart({reflection:1});el('off').onclick=()=>restart({reflection:0});el('left').onclick=()=>restart({angle:angle-.55});el('right').onclick=()=>restart({angle:angle+.55});el('again').onclick=()=>restart();el('stop').onclick=()=>stopRendering();
let dragStart=null;
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);dragStart=e.clientX;canvas.style.cursor='grabbing'};
canvas.onpointerup=e=>{if(dragStart===null)return;const dx=e.clientX-dragStart;dragStart=null;canvas.style.cursor='grab';if(Math.abs(dx)>5)restart({angle:angle+dx*.009});};
canvas.onpointercancel=()=>{dragStart=null;canvas.style.cursor='grab'};
init().then(()=>{controls.forEach(id=>el(id).disabled=false);hud.textContent='已載入 · '+window.info.triangles.toLocaleString()+' 三角形';if(!qs.has('manual'))window.run(Number(el('samples').value))}).catch(failure);
