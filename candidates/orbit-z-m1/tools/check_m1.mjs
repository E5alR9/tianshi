// ORBIT Z m1 minimal checks (ACCEPTANCE item 2 + role 12 rule). Usage: node check_m1.mjs <before_v10_near.bin> <after_m1_near.bin>
import fs from 'node:fs';
function parse(path){
  const b=fs.readFileSync(path); const n=b.readUInt32LE(0), count=b.readUInt32LE(4);
  const ax=[8,12,16].map(o=>+b.readFloatLE(o).toFixed(4));
  const wide=b.length===20+n*12+count*4;
  if(!wide && b.length!==20+n*12+count*2) throw new Error('bad size '+path);
  const V=[]; for(let i=0;i<n;i++){const o=20+i*12; V.push({raw:b.subarray(o,o+12),p:[0,2,4].map(k=>b.readInt16LE(o+k)/10000),nrm:[6,7,8].map(k=>b.readInt8(o+k)),m:b[o+9],g:b[o+10]});}
  const idx=new Uint32Array(count); const io=20+n*12;
  for(let i=0;i<count;i++) idx[i]=wide?b.readUInt32LE(io+i*4):b.readUInt16LE(io+i*2);
  return {b,n,count,ax,wide,V,idx};
}
const A=parse(process.argv[2]), C=parse(process.argv[3]);
const out={};
out.headerAx={before:A.ax, after:C.ax, equal:JSON.stringify(A.ax)===JSON.stringify(C.ax)};
const groups=[...new Set(C.V.map(v=>v.g))].sort((a,b)=>a-b);
out.groups={present:groups, ok:JSON.stringify(groups)===JSON.stringify([0,1,2,3,4,5,6,7,8])};
const plate=C.V.map((v,i)=>[v,i]).filter(([v])=>v.m===28);
let plateFaces=0; for(let i=0;i<C.count;i+=3){ if(C.V[C.idx[i]].m===28) plateFaces++; }
const plateA=A.V.filter(v=>v.m===28).map(v=>v.raw.toString('hex')).sort().join(), plateC=plate.map(([v])=>v.raw.toString('hex')).sort().join();
out.plate28={verts:plate.length, faces:plateFaces, identicalToBefore:plateA===plateC, ok:plate.length===8&&plateFaces===4&&plateA===plateC};
function bbox(M){const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9]; for(const v of M.V) for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],v.p[k]);hi[k]=Math.max(hi[k],v.p[k]);} return {lo,hi,size:hi.map((h,k)=>+(h-lo[k]).toFixed(4))};}
const bbA=bbox(A), bbC=bbox(C);
out.bbox={before:bbA, after:bbC, sizeDeltaPct:bbA.size.map((s,k)=>+(Math.abs(bbC.size[k]-s)/s*100).toFixed(4))};
const uniqPos=new Set(C.V.map(v=>v.raw.subarray(0,6).toString('hex'))).size;
const uniqRec=new Set(C.V.map(v=>v.raw.toString('hex'))).size;
out.vertices={stored:C.n, uniquePositions:uniqPos, uniqueRecords:uniqRec, triangles:C.count/3, indexWidth:C.wide?'uint32':'uint16', maxIndex:C.idx.reduce((a,b)=>b>a?b:a,0), uint16Headroom:65535-(C.n-1)};
let zeroN=0,degen=0,bad=0,mixed=0;
for(const v of C.V){ if(Math.hypot(...v.nrm)/127<0.5) zeroN++; }
for(let i=0;i<C.count;i+=3){const [a,b,c]=[C.idx[i],C.idx[i+1],C.idx[i+2]];
  if(a>=C.n||b>=C.n||c>=C.n){bad++;continue;}
  if(a===b||b===c||a===c){degen++;continue;}
  const pa=C.V[a].p,pb=C.V[b].p,pc=C.V[c].p; const ab=pb.map((x,k)=>x-pa[k]), ac=pc.map((x,k)=>x-pa[k]);
  const cr=[ab[1]*ac[2]-ab[2]*ac[1],ab[2]*ac[0]-ab[0]*ac[2],ab[0]*ac[1]-ab[1]*ac[0]];
  if(Math.hypot(...cr)<1e-10) degen++;
  if(C.V[a].m!==C.V[b].m||C.V[a].m!==C.V[c].m||C.V[a].g!==C.V[b].g||C.V[a].g!==C.V[c].g) mixed++;
}
out.meshIntegrity={zeroNormals:zeroN, degenerateTris:degen, badIndices:bad, mixedMaterialOrGroupTris:mixed};
// diff vs before: only material bytes may change
let diffBytes=0, nonMatDiff=0, posMoved=0; const changes={};
if(A.b.length===C.b.length){ for(let i=0;i<A.b.length;i++){ if(A.b[i]!==C.b[i]){ diffBytes++; const rel=i-20; const inV=rel>=0&&rel<A.n*12; if(!(inV && rel%12===9)) nonMatDiff++; } } }
else nonMatDiff=-1;
for(let i=0;i<Math.min(A.n,C.n);i++){ const a=A.V[i], c=C.V[i];
  if(a.m!==c.m||a.g!==c.g){ const k=`g${a.g}: m${a.m}->m${c.m}`+(a.g!==c.g?` g${a.g}->g${c.g}`:''); changes[k]=(changes[k]||0)+1; }
  if(!a.raw.subarray(0,9).equals(c.raw.subarray(0,9))||a.raw[10]!==c.raw[10]||a.raw[11]!==c.raw[11]) posMoved++;
}
out.diffVsV10={sameLength:A.b.length===C.b.length, changedBytes:diffBytes, changedBytesOutsideMaterialByte:nonMatDiff, verticesWithNonMaterialChange:posMoved, materialChanges:changes};
// role 12 audit
function r12(M){const r={}; for(const v of M.V) if(v.m===12){const k='g'+v.g; r[k]=(r[k]||0)+1;} return r;}
const mats=[...new Set(C.V.map(v=>v.m))].sort((a,b)=>a-b), matsA=[...new Set(A.V.map(v=>v.m))].sort((a,b)=>a-b);
const after12=r12(C);
out.role12={before_vertices_by_group:r12(A), after_vertices_by_group:after12,
  rotatingGroupsClean:[1,2,3,4].every(g=>!after12['g'+g]),
  calipersKept:[5,6,7,8].every(g=>after12['g'+g]===(r12(A)['g'+g]||0)) && [5,6,7,8].every(g=>after12['g'+g]>0),
  bodyRole12:after12['g0']||0,
  materialsBefore:matsA, materialsAfter:mats, newMaterials:mats.filter(m=>!matsA.includes(m)),
  role1VerticesBefore:A.V.filter(v=>v.m===1).length, role1VerticesAfter:C.V.filter(v=>v.m===1).length};
out.role12.ok=out.role12.rotatingGroupsClean&&out.role12.calipersKept&&out.role12.bodyRole12===0&&out.role12.newMaterials.length===0&&out.role12.role1VerticesBefore===out.role12.role1VerticesAfter;
out.pass=out.headerAx.equal&&out.groups.ok&&out.plate28.ok&&out.bbox.sizeDeltaPct.every(p=>p===0)&&!C.wide&&C.n<=65536
  &&zeroN===0&&degen===0&&bad===0&&mixed===0&&out.diffVsV10.changedBytesOutsideMaterialByte===0&&out.role12.ok;
console.log(JSON.stringify(out,null,1));
