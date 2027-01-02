// 小地圖上的車：實心導航箭頭，尖端＝車頭方向（主人 2027-01-02：「用^ 才有方向性」＋參考圖）。左上小地圖和中控共用
const TianshiArrow=(()=>{
 let fitFor=null,A=null;
 /** 世界座標 → 地圖座標的縮放（可能翻面），從賽道點算出來 */
 const fit=t=>{if(fitFor===t)return A;fitFor=t;const P=t.pts,n=t.N,f=(a,b)=>{let ma=0,mb=0,s=0,v=0;for(let i=0;i<n;i++){ma+=P[i][a]/n;mb+=P[i][b]/n}for(let i=0;i<n;i++){s+=(P[i][a]-ma)*(P[i][b]-mb);v+=(P[i][a]-ma)**2}return v?s/v:0};const x=f('x','mx'),z=f('z','mz');return A=Math.abs(x)>1e-6&&Math.abs(z)>1e-6&&Math.abs(Math.abs(x/z)-1)<.05?[x,z]:null};
 /** 這台車在地圖上朝哪（弧度，0＝往上） */
 const angle=(t,c)=>{const k=fit(t),b=c.phys?.basis?.[1];if(k&&b)return Math.atan2(-b[0]*k[0],b[2]*k[1]);const p=t.view(c.d),q=t.view(c.d+5);return Math.atan2(q.mx-p.mx,-(q.mz-p.mz))};
 /** size＝箭頭一半的長度 */
 const draw=(g,x,y,a,size,fill,line=size*.16)=>{g.save();g.translate(x,y);g.rotate(a);g.beginPath();g.moveTo(0,-size);g.lineTo(size*.86,size);g.lineTo(0,size*.56);g.lineTo(-size*.86,size);g.closePath();g.lineJoin='round';g.fillStyle=fill;g.fill();g.strokeStyle='#05070d';g.lineWidth=line;g.stroke();g.restore()};
 return {draw,angle}})();
