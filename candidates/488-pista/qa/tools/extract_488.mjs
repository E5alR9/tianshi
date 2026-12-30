// Extract Lamborghini Ferrari 488 Pista (car id 17) near/far meshes from the repo packages.
// Parser logic copied from /workspace/tianshi/orbit-z/tools/extract.mjs (read-only reference).
// Usage: node tools/extract_huracan.mjs <repo_root> <out_dir>
import fs from 'fs';
const repo = process.argv[2] || '.', outdir = process.argv[3] || 'meshes';
const s = fs.readFileSync(repo + '/packages.js', 'utf8');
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
const want={'media/car17.bin':'car17-near.bin','media/far17.bin':'far17-far.bin'};
const log={};
for (const [k,name] of Object.entries(want)) {
 const [f,o,n]=manifest[k];
 let data=new Uint8Array(fs.readFileSync(repo+'/'+f)).subarray(o,o+n);
 const packed=!!meshRecords[k];
 if(packed) data=unpackMesh(data,...meshRecords[k]);
 fs.writeFileSync(outdir+'/'+name, data);
 log[k]={package:f,offset:o,packedBytes:n,packed,outBytes:data.length,out:name};
}
console.log(JSON.stringify(log,null,1));
