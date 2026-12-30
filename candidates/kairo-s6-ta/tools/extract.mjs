#!/usr/bin/env node
// Based on the Orbit Z extractor; reads packages.js manifest only.
import vmMod from 'vm';
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import {fileURLToPath} from 'url';
const here=path.dirname(fileURLToPath(import.meta.url));
const repo=path.resolve(process.argv[2]||path.join(here,'../../..'));
const outdir=path.resolve(process.argv[3]||path.join(here,'../extracted'));
const track=fs.readFileSync(path.join(repo,'track.js'),'utf8');
const start=track.indexOf('const carlist=[');
const arr=track.slice(track.indexOf('[',start),track.indexOf('].map(',start)+1);
const vm=vmMod;
const cars=vm.runInNewContext(arr);
const compare=process.env.KAIRO_COMPARE_S6==='1';
const ids=cars.flatMap((c,i)=>c[0]==='KAIRO'&&c[1]===(compare?'S6':'S6 TA')?[i]:[]);
if(ids.length!==1)throw Error('Cannot uniquely identify KAIRO S6 TA');
const id=ids[0];
const s=fs.readFileSync(repo+'/packages.js','utf8');
function obj(name){const a=s.indexOf('const '+name+'=')+name.length+7; let depth=0;
for(let i=a;i<s.length;i++){const c=s[i]; if(c==='{')depth++; else if(c==='}'){depth--; if(!depth)return JSON.parse(s.slice(a,i+1))}}}
const manifest=obj('manifest'), meshRecords=obj('meshRecords');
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
fs.mkdirSync(outdir,{recursive:true});
const records={car:id,definition:cars[id],meshes:{}};
for (const k of Object.keys(manifest)) {
 if(k!=='media/car'+id+'.bin'&&k!=='media/far'+id+'.bin')continue;
 const [f,o,n]=manifest[k];
 let data=new Uint8Array(fs.readFileSync(repo+'/'+f)).subarray(o,o+n);
 if(meshRecords[k]) data=unpackMesh(data,...meshRecords[k]);
 const lod=k.includes('/car')?'near':'far';
 fs.writeFileSync(path.join(outdir,lod+'.bin'),data);
 records.meshes[lod]={key:k,package:f,offset:o,packedBytes:n,decodedBytes:data.length,packed:!!meshRecords[k],sha256:crypto.createHash('sha256').update(data).digest('hex')};
}
if(Object.keys(records.meshes).length!==2)throw Error('Missing KAIRO S6 TA mesh');
fs.writeFileSync(path.join(outdir,'extract.json'),JSON.stringify(records,null,2)+'\n');
console.log('Extracted KAIRO',compare?'S6':'S6 TA',id,JSON.stringify(records.meshes));
