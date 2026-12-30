// Read-only role 12 audit. Usage: node audit_role12.mjs <bin> [label]
import fs from 'node:fs'; import crypto from 'node:crypto';
const p=process.argv[2]; const b=fs.readFileSync(p);
const n=b.readUInt32LE(0), count=b.readUInt32LE(4); const wide=b.length===20+n*12+count*4;
const V=[]; for(let i=0;i<n;i++){const o=20+i*12; V.push({p:[0,2,4].map(k=>b.readInt16LE(o+k)/10000),m:b[o+9],g:b[o+10]});}
const io=20+n*12; const idx=[]; for(let i=0;i<count;i++) idx.push(wide?b.readUInt32LE(io+i*4):b.readUInt16LE(io+i*2));
const triV={}, triT={};
for(let i=0;i<count;i+=3){const v=V[idx[i]]; if(v.m===12){const k='g'+v.g; triT[k]=(triT[k]||0)+1;}}
const res={file:p,label:process.argv[3]||'',sha256:crypto.createHash('sha256').update(b).digest('hex'),verts:n,tris:count/3,groups:{}};
for(let g=0;g<=8;g++){
  const vs=V.filter(v=>v.g===g&&v.m===12); if(!vs.length && !(g>=1)) continue;
  const e={role12_vertices:vs.length, role12_triangles:triT['g'+g]||0};
  if(vs.length){ e.x=[Math.min(...vs.map(v=>v.p[0])),Math.max(...vs.map(v=>v.p[0]))].map(x=>+x.toFixed(4));
    e.y=[Math.min(...vs.map(v=>v.p[1])),Math.max(...vs.map(v=>v.p[1]))].map(x=>+x.toFixed(4));
    e.z=[Math.min(...vs.map(v=>v.p[2])),Math.max(...vs.map(v=>v.p[2]))].map(x=>+x.toFixed(4)); }
  if(g>=1&&g<=4){ const c={}; for(let i=0;i<count;i+=3){const v=V[idx[i]]; if(v.g===g) c['m'+v.m]=(c['m'+v.m]||0)+1;} e.group_tris_by_material=c;
    const rim=Object.entries(c).filter(([m])=>!['m5','m10','m12'].includes(m)).sort((a,b)=>b[1]-a[1]); e.most_common_rim_body_material=rim[0]?.[0];
    // radius from wheel centre (tyre bbox centre)
    const ty=V.filter(v=>v.g===g&&v.m===10); const cy=(Math.min(...ty.map(v=>v.p[1]))+Math.max(...ty.map(v=>v.p[1])))/2, cz=(Math.min(...ty.map(v=>v.p[2]))+Math.max(...ty.map(v=>v.p[2])))/2;
    if(vs.length) e.radius_from_wheel_centre=[Math.min(...vs.map(v=>Math.hypot(v.p[1]-cy,v.p[2]-cz))),Math.max(...vs.map(v=>Math.hypot(v.p[1]-cy,v.p[2]-cz)))].map(x=>+x.toFixed(4));
    e.classification = vs.length? 'rotating wheel group: role 12 misuse (hub centre cap) -> should become '+e.most_common_rim_body_material : 'clean';
  } else if(g>=5) e.classification='fixed caliper group: role 12 legitimate, keep';
  else e.classification= vs.length? 'body role 12 present' : 'body: no role 12';
  res.groups['g'+g]=e;
}
console.log(JSON.stringify(res,null,1));
