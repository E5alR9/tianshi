import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import {fileURLToPath} from 'url';

// Based on orbit-z/tools/extract.mjs; extracts only PULSE LM.
const here=path.dirname(fileURLToPath(import.meta.url));
const repo=path.resolve(process.argv[2]||path.join(here,'../../..'));
const outdir=path.resolve(process.argv[3]||path.join(here,'../baseline'));
const s=fs.readFileSync(path.join(repo,'packages.js'),'utf8');
function obj(name){const key='const '+name+'=';const k=s.indexOf(key);if(k<0)throw Error('Missing '+name);const a=k+key.length;let depth=0;
for(let i=a;i<s.length;i++){const c=s[i];if(c==='{')depth++;else if(c==='}'){depth--;if(!depth)return JSON.parse(s.slice(a,i+1))}}throw Error('Invalid '+name)}
const manifest=obj('manifest'),meshRecords=obj('meshRecords');

function carIndex(){
 for(const f of ['game.js','track.js','practice-worker.js']){
  const p=path.join(repo,f);if(!fs.existsSync(p))continue;
  const t=fs.readFileSync(p,'utf8'),a=t.indexOf('const carlist=[');
  if(a<0)continue;
  const b=t.indexOf('.map(',a);
  const rows=[...t.slice(a,b).matchAll(/^\s*\[\s*'([^']*)'\s*,\s*'([^']*)'/gm)];
  const i=rows.findIndex(r=>r[1]==='PULSE'&&r[2]==='LM');
  if(i>=0)return {i,file:f};
 }
 throw Error('PULSE LM not found');
}
function unpackMesh(block,size,checksum){
 const lanes=new Uint8Array(size),out=new Uint8Array(size);
 let src=0,dst=0;
 const invalid=()=>{throw Error('Invalid packed mesh')};
 function length(n){ if(n===15){let extra; do{if(src>=block.length)invalid();extra=block[src++];n+=extra}while(extra===255)} return n }
 while(src<block.length){
  const token=block[src++],literals=length(token>>>4);
  if(src+literals>block.length||dst+literals>size)invalid();
  lanes.set(block.subarray(src,src+literals),dst);src+=literals;dst+=literals;
  if(src===block.length)break;
  if(src+2>block.length)invalid();
  const offset=block[src++]|block[src++]<<8,match=length(token&15)+4;
  if(!offset||offset>dst||dst+match>size)invalid();
  for(let j=0;j<match;j++,dst++)lanes[dst]=lanes[dst-offset]
 }
 if(dst!==size||size<20)invalid();
 const view=new DataView(lanes.buffer),n=view.getUint32(0,true),indices=view.getUint32(4,true);
 const indexStride=(size-20-12*n)/indices;
 if(indexStride!==2&&indexStride!==4)invalid();
 out.set(lanes.subarray(0,20));src=20;
 for(const [start,count,stride] of [[20,n,12],[20+12*n,indices,indexStride]])
  for(let lane=0;lane<stride;lane++){
   let previous=0;
   for(let j=start+lane;j<start+count*stride;j+=stride){
    out[j]=lanes[src++]+previous;
    if(stride!==12)previous=out[j]
   }
  }
 let hash=2166136261;
 for(let j=0;j<size;j++)hash=Math.imul(hash^out[j],16777619);
 if((hash>>>0)!==checksum)invalid();
 return out
}

const {i,file}=carIndex();
fs.mkdirSync(outdir,{recursive:true});
const result={car:'PULSE LM',index:i,catalog:file,coordinateSystem:'engine: +X driver left, forward -Y, +Z up; metres',meshes:{}};
for(const [lod,k] of [['near','media/car'+i+'.bin'],['far','media/far'+i+'.bin']]){
 if(!manifest[k])throw Error('Missing '+k);
 const [f,o,n]=manifest[k];
 let data=new Uint8Array(fs.readFileSync(path.join(repo,f))).subarray(o,o+n);
 if(meshRecords[k])data=unpackMesh(data,...meshRecords[k]);
 const out=k.slice(6);
 fs.writeFileSync(path.join(outdir,out),data);
 result.meshes[lod]={asset:k,container:f,offset:o,packedBytes:n,file:out,bytes:data.length,checksumVerified:!!meshRecords[k],sha256:crypto.createHash('sha256').update(data).digest('hex')};
}
result.relatedAssets=Object.fromEntries(Object.entries(manifest).filter(([k])=>{const m=k.match(/^media\/[a-zA-Z_-]+(\d+)\.[a-z0-9]+$/);return m&&Number(m[1])===i}));
fs.writeFileSync(path.join(outdir,'extraction.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify({index:i,catalog:file,meshes:result.meshes},null,2));
