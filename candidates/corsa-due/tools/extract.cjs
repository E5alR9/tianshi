const fs=require('fs'), path=require('path');
const repo=process.argv[2]||path.resolve(__dirname,'../../..'), outdir=process.argv[3]||path.resolve(__dirname,'../mesh');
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

const crypto=require('crypto');
const t=fs.readFileSync(repo+'/track.js','utf8');
const rows=t.split('\n').filter(l=>/^ \['/.test(l));
const matches=rows.map((l,i)=>({l,i})).filter(o=>/^ \['CORSA','DUE'/.test(o.l));
if(matches.length!==1)throw Error('CORSA DUE not uniquely found');
const car=matches[0].i;
fs.mkdirSync(outdir,{recursive:true});
const info={car,indexSource:'track.js carlist',assets:{}};
for(const kind of ['car','far']){
 const k='media/'+kind+car+'.bin';
 if(!manifest[k])throw Error('Missing '+k);
 const [f,o,n]=manifest[k];
 let data=new Uint8Array(fs.readFileSync(repo+'/'+f)).subarray(o,o+n);
 if(meshRecords[k])data=unpackMesh(data,...meshRecords[k]);
 const name=kind+car+'.bin';
 fs.writeFileSync(path.join(outdir,name),data);
 info.assets[k]={file:name,pack:f,offset:o,packedBytes:n,bytes:data.length,checksumVerified:!!meshRecords[k],sha256:crypto.createHash('sha256').update(data).digest('hex')};
}
fs.writeFileSync(path.join(outdir,'manifest.json'),JSON.stringify(info,null,2)+'\n');
console.log(JSON.stringify(info,null,2));
for(const [k,v] of Object.entries(manifest))if(new RegExp('(^|[^0-9])'+car+'([^0-9]|$)').test(k))console.error(k,JSON.stringify(v));
