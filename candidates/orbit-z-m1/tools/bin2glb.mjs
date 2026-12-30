// Convert tianshi packed car mesh (.bin) to GLB, split into objects by group/material.
import fs from 'fs';
import { parse } from './stats.mjs';
const MATS={
 1:['paint',[0.66,0.74,0.84,1],0.68,0.21],
 2:['glass',[0.01,0.02,0.04,1],0.21,0.115],
 3:['dark_trim_3',[0.03,0.03,0.035,1],0.5,0.3],
 4:['trim_4',[0.05,0.055,0.07,1],0.5,0.26],
 5:['sidewall',[0.02,0.02,0.025,1],0,0.56],
 6:['chrome',[0.72,0.79,0.87,1],0.99,0.138],
 7:['alloy',[0.33,0.345,0.37,1],0.93,0.235],
 8:['headlamp',[0.68,0.88,1,1],0.14,0.112],
 9:['taillamp',[1,0.012,0.002,1],0.23,0.18],
 10:['tyre',[0.014,0.015,0.018,1],0,0.517],
 11:['rotor_11',[0.194,0.197,0.205,1],0.78,0.39],
 12:['caliper',[1,0.056,0.005,1],0.4,0.19],
 13:['indicator',[1,0.18,0.014,1],0.15,0.26],
 14:['dark_gloss_14',[0.01,0.015,0.02,1],0.43,0.113],
 16:['black_plastic',[0.01,0.012,0.018,1],0.18,0.58],
 19:['underbody',[0.023,0.024,0.027,1],0.12,0.56],
 25:['plate_bg',[0.02,0.025,0.03,1],0.28,0.44],
 27:['plate_frame',[0.38,0.405,0.438,1],0.76,0.265],
 28:['plate',[0.9,0.9,0.9,1],0.05,0.35],
};
const GROUP={0:'body',1:'wheel_FL',2:'wheel_FR',3:'wheel_RL',4:'wheel_RR',5:'caliper_FL',6:'caliper_FR',7:'caliper_RL',8:'caliper_RR'};
const [,,src,dst]=process.argv;
const a=parse(src);
const parts=new Map();
for(let i=0;i<a.count;i+=3){const t=[a.idx[i],a.idx[i+1],a.idx[i+2]];const v=a.V[t[0]];const k=v.g+'_'+v.m;if(!parts.has(k))parts.set(k,{g:v.g,m:v.m,tris:[]});parts.get(k).tris.push(t)}
const buffers=[];let offset=0;const views=[],accs=[],meshes=[],nodes=[],materials=[],matIndex=new Map();
function push(arr,typed,target){const b=Buffer.from(typed.buffer,typed.byteOffset,typed.byteLength);const pad=(4-(offset%4))%4;if(pad){buffers.push(Buffer.alloc(pad));offset+=pad}
 views.push({buffer:0,byteOffset:offset,byteLength:b.length,target});buffers.push(b);offset+=b.length;return views.length-1}
for(const [id,[name,col,metal,rough]] of Object.entries(MATS)){matIndex.set(+id,materials.length);const m={name:'m'+id+'_'+name,pbrMetallicRoughness:{baseColorFactor:col,metallicFactor:metal,roughnessFactor:rough}};
 if(+id===8)m.emissiveFactor=[0.6,0.8,1]; if(+id===9)m.emissiveFactor=[1,0.05,0.02]; if(+id===13)m.emissiveFactor=[1,0.3,0.02];
 materials.push(m)}
for(const p of [...parts.values()].sort((x,y)=>x.g-y.g||x.m-y.m)){
 const map=new Map();const pos=[],nor=[];const ind=[];
 for(const t of p.tris) for(const k of t){ if(!map.has(k)){map.set(k,map.size);const v=a.V[k];
   // game (x,y,z) z-up, front -y  ->  glTF y-up: (x, z, -y) so front is +z? Use (x, z, y) keeps handedness? 
   // Blender glTF importer maps glTF (x,y,z) -> blender (x,-z,y). We want blender coords = game coords (x,y,z): so glTF = (x, z, -y).
   pos.push(v.p[0],v.p[2],-v.p[1]); const L=Math.hypot(...v.nrm)||1; nor.push(v.nrm[0]/L,v.nrm[2]/L,-v.nrm[1]/L);} ind.push(map.get(k)); }
 const P=new Float32Array(pos),N=new Float32Array(nor);const I=new Uint32Array(ind);
 const mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];for(let i=0;i<P.length;i+=3)for(let c=0;c<3;c++){mn[c]=Math.min(mn[c],P[i+c]);mx[c]=Math.max(mx[c],P[i+c])}
 const pv=push(P,P,34962);accs.push({bufferView:pv,componentType:5126,count:P.length/3,type:'VEC3',min:mn,max:mx});const pa=accs.length-1;
 const nv=push(N,N,34962);accs.push({bufferView:nv,componentType:5126,count:N.length/3,type:'VEC3'});const na=accs.length-1;
 const iv=push(I,I,34963);accs.push({bufferView:iv,componentType:5125,count:I.length,type:'SCALAR'});const ia=accs.length-1;
 if(!matIndex.has(p.m)){matIndex.set(p.m,materials.length);materials.push({name:'m'+p.m,pbrMetallicRoughness:{baseColorFactor:[0.5,0.2,0.5,1]}})}
 meshes.push({name:(GROUP[p.g]||'g'+p.g)+'__m'+p.m+'_'+(MATS[p.m]?.[0]||''),primitives:[{attributes:{POSITION:pa,NORMAL:na},indices:ia,material:matIndex.get(p.m)}]});
 nodes.push({name:meshes[meshes.length-1].name,mesh:meshes.length-1});
}
const bin=Buffer.concat(buffers);
const json={asset:{version:'2.0',generator:'tianshi bin2glb'},scene:0,scenes:[{nodes:nodes.map((_,i)=>i)}],nodes,meshes,materials,accessors:accs,bufferViews:views,buffers:[{byteLength:bin.length}]};
let js=Buffer.from(JSON.stringify(json));const jp=(4-js.length%4)%4;if(jp)js=Buffer.concat([js,Buffer.alloc(jp,0x20)]);
const bp=(4-bin.length%4)%4;const binp=bp?Buffer.concat([bin,Buffer.alloc(bp)]):bin;
const head=Buffer.alloc(12);head.write('glTF',0);head.writeUInt32LE(2,4);head.writeUInt32LE(12+8+js.length+8+binp.length,8);
const jh=Buffer.alloc(8);jh.writeUInt32LE(js.length,0);jh.writeUInt32LE(0x4E4F534A,4);
const bh=Buffer.alloc(8);bh.writeUInt32LE(binp.length,0);bh.writeUInt32LE(0x004E4942,4);
fs.writeFileSync(dst,Buffer.concat([head,jh,js,bh,binp]));
console.log('wrote',dst,'parts',meshes.length);
