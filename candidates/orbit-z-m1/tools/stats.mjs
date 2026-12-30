import fs from 'fs';
export function parse(path){
 const b=fs.readFileSync(path); const n=b.readUInt32LE(0), count=b.readUInt32LE(4);
 const ax=[8,12,16].map(o=>b.readFloatLE(o));
 const wide=(b.length-20-n*12)/count===4;
 const idx=new (wide?Uint32Array:Uint16Array)(count);
 for(let i=0;i<count;i++) idx[i]= wide? b.readUInt32LE(20+n*12+i*4): b.readUInt16LE(20+n*12+i*2);
 const V=[];
 for(let j=0;j<n;j++){const o=20+j*12; V.push({p:[b.readInt16LE(o)*.0001,b.readInt16LE(o+2)*.0001,b.readInt16LE(o+4)*.0001], nrm:[b.readInt8(o+6),b.readInt8(o+7),b.readInt8(o+8)], m:b[o+9], g:b[o+10], x:b[o+11]})}
 return {n,count,ax,wide,idx,V,len:b.length};
}
if (process.argv[1] && process.argv[1].endsWith('stats.mjs')) {
 const dir=process.argv[2];
 const names=['VANTA R9','KAIRO S6','BRUTE V8','ZENITH X','ION RS','LYRA GT','CORSA SP','REIKA 86','PULSE LM','ORBIT Z','GT-R','MX-5','911','HURACAN','SUPRA','M4','F40','488','REVUELTO','P1','KAIRO S6 TA','BRUTE GTX','ION RX4','CORSA DUE','PULSE LT'];
 console.log('id name | near: verts tris idx | far: verts tris | bbox near (x y z) | ax');
 for(let id=0;id<25;id++){
  const a=parse(dir+'/car'+id+'.bin'), f=parse(dir+'/far'+id+'.bin');
  const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
  for(const v of a.V) for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],v.p[k]);hi[k]=Math.max(hi[k],v.p[k])}
  console.log(id, names[id].padEnd(11), '| near', a.n, a.count/3, a.wide?'u32':'u16', a.len, '| far', f.n, f.count/3, f.wide?'u32':'u16', '| size', hi.map((h,k)=>(h-lo[k]).toFixed(3)).join(' x '), '| lo', lo.map(x=>x.toFixed(3)).join(','), 'hi', hi.map(x=>x.toFixed(3)).join(','), '| ax', a.ax.map(x=>x.toFixed(4)).join(','), 'farax', f.ax.map(x=>x.toFixed(4)).join(','));
 }
}
