from render import *

TOL=-1e-5

def poses(c,g):
 if g>2:return [0.]
 return [-.52,-.39,-.26,-.13,0,.13,.26,.39,.52]

def loc(c,g,j,d=None):
 if j is None:return dict(part='',x_m='',y_m='',z_m='')
 i=int(c.w[g]['bi'][j]);p=c.m['T'][i].mean(0)
 return dict(part=f"r{int(c.m['role'][i])} {NAMES.get(int(c.m['role'][i]),'')}",
             triangle=i,x_m=round(float(p[0]),4),y_m=round(float(p[1]),4),z_m=round(float(p[2]),4))

def capacity(series,mask):
 """Last sampled mm before first contact, scanning upward from rest to 225 mm."""
 for b in range(0,226):
   d=series[b]
   vals=np.where(mask,d,1e9)
   j=int(np.argmin(vals))
   if vals[j]<TOL:
      return (None if b==0 else b-1),b,j
 return 225,None,None

def run_sweeps(cars):
 static=[];dyn=[];samples=[];mech=[];spinrows=[]
 highlights={}
 for lod,c in cars.items():
  m=c.m;wb=float(m['ax'][0]+m['ax'][1])
  for g,w in c.w.items():
   tyre=(m['group']==g)&(m['role']==10)
   wheelpart=(m['group']==g)&(m['role']!=10)
   wheel=m['group']==g
   cal=m['group']==g+4
   d0=c.cylinder(g);j0=int(np.argmin(d0))
   hit=d0<TOL
   if hit.any():highlights[(lod,g)]=w['bi'][hit]
   for name,mask in [('輪胎',tyre),('輪圈及旋轉煞車件',wheelpart),('卡鉗',cal)]:
      n,h=c.intersections(mask,w['B'],g)
      static.append(dict(lod=lod,wheel=w['label'],group=g,assembly=name,
        actual_intersecting_pairs=n,actual_body_triangles=int((h>0).sum()),
        actual_parts=json.dumps(parts(c,w['bi'],h),ensure_ascii=False),
        cylinder_min_clearance_mm=mm(d0[j0]) if name=='輪胎' else '',
        cylinder_body_triangles=int(hit.sum()) if name=='輪胎' else '',
        cylinder_parts=json.dumps(parts(c,w['bi'][hit]),ensure_ascii=False) if name=='輪胎' else '',
        **(loc(c,g,j0) if name=='輪胎' else loc(c,g,int(np.argmax(h)) if n else None))))
   # Separate diagnostic exclusion only; primary results always include the entire body.
   basefree=~hit
   paint=m['role'][w['bi']]==1
   upper=np.ones(len(w['B']),bool)
   cen=w['B'].mean(1)
   upper=(cen[:,2]>=w['h'][2]) & (np.abs(cen[:,1]-w['h'][1])<=w['R']*.5)

   for rack in poses(c,g):
    yaw=ack(rack,w['h'][0],wb)
    series={b:c.cylinder(g,yaw,b/1000) for b in range(-72,226)}
    cap,first,j=capacity(series,np.ones(len(w['B']),bool))
    dcap,dfirst,dj=capacity(series,basefree)
    pcap,pfirst,pj=capacity(series,paint)
    ucap,ufirst,uj=capacity(series,upper)
    dr=series[0];jr=int(np.argmin(dr))
    operating=np.stack([series[b] for b in range(-72,106)])
    k=np.unravel_index(int(np.argmin(operating)),operating.shape)
    droop=''
    if (dr<TOL).any():
       droop='未在−72 mm內解除'
       for b in range(-1,-73,-1):
          if not (series[b]<TOL).any():
             droop=b;break
    kind='直行' if rack==0 else ('內輪' if yaw*w['h'][0]>0 else '外輪')
    hitposes=[b for b in range(-72,106) if (series[b]<TOL).any()]
    # envelope of actual translated tyre bounding boxes
    tp=m['p'][np.unique(m['idx'][tyre])]
    tp=forward(tp,w['h'],yaw,0)
    lo=tp.min(0);hi=tp.max(0)
    dyn.append(dict(lod=lod,wheel=w['label'],group=g,rack_rad=round(rack,3),
      rack_deg=round(math.degrees(rack),2),wheel_angle_rad=round(yaw,5),
      wheel_angle_deg=round(math.degrees(yaw),2),turn=kind,
      max_compression_mm=0 if cap is None else cap,
      first_contact_mm='' if first is None else first,
      droop_to_clear_mm=droop,
      rest_min_clearance_mm=mm(dr[jr]),
      operating_collision_poses=len(hitposes),operating_poses=178,
      operating_colliding_triangles_peak=max(int((series[b]<TOL).sum()) for b in range(-72,106)),
      operating_peak_pairs_tire='', # filled below
      operating_min_clearance_mm=mm(operating[k]),
      operating_min_at_mm=int(k[0]-72),
      min_part=loc(c,g,int(k[1]))['part'],min_x_m=loc(c,g,int(k[1]))['x_m'],
      min_y_m=loc(c,g,int(k[1]))['y_m'],min_z_m=loc(c,g,int(k[1]))['z_m'],
      diagnostic_excluding_static_hits_mm=0 if dcap is None else dcap,
      diagnostic_limit_part=loc(c,g,dj)['part'],
      diagnostic_paint_only_mm=0 if pcap is None else pcap,
      diagnostic_upper_only_mm=0 if ucap is None else ucap,
      envelope_x_min_m=round(float(lo[0]),4),envelope_x_max_m=round(float(hi[0]),4),
      envelope_y_min_m=round(float(lo[1]),4),envelope_y_max_m=round(float(hi[1]),4),
      envelope_z_min_droop_m=round(float(lo[2]-.072),4),
      envelope_z_max_compressed_m=round(float(hi[2]+.105),4),
      **loc(c,g,j)))
    peak=0
    for b in sorted(set([-72,-36,0,10,20,30,50,75,105,150,220])):
      nt,ht=c.intersections(tyre,w['B'],g,yaw,b/1000)
      dd=series[b];jj=int(np.argmin(dd))
      samples.append(dict(lod=lod,wheel=w['label'],rack_rad=round(rack,3),
        wheel_angle_deg=round(math.degrees(yaw),2),compression_mm=b,
        cylinder_min_clearance_mm=mm(dd[jj]),cylinder_body_triangles=int((dd<TOL).sum()),
        tyre_intersection_pairs=nt,
        tyre_intersection_parts=json.dumps(parts(c,w['bi'],ht),ensure_ascii=False),
        **loc(c,g,jj)))
      if -72<=b<=105:peak=max(peak,nt)
    dyn[-1]['operating_peak_pairs_tire']=peak

    # Mechanical surface intersections: every 15 mm across operating range, plus 105.
    for b in [-72,-60,-45,-30,-15,0,15,30,45,60,75,90,105,150,220]:
      nc,hc=c.intersections(cal,w['B'],g,yaw,b/1000)
      # A symmetric wheel is sampled at three spin angles during selected poses.
      nw,hw=c.intersections(wheelpart,w['B'],g,yaw,b/1000,0)
      nw2=nw
      if b in (0,105):
        for sp in (math.pi/3,2*math.pi/3):
          nn,hh=c.intersections(wheelpart,w['B'],g,yaw,b/1000,sp)
          if nn>nw2:
             nw2=nn;hw=hh
      mech.append(dict(lod=lod,wheel=w['label'],rack_rad=round(rack,3),
        wheel_angle_deg=round(math.degrees(yaw),2),compression_mm=b,
        caliper_body_pairs=nc,caliper_body_parts=json.dumps(parts(c,w['bi'],hc),ensure_ascii=False),
        wheel_components_body_pairs_max=nw2,
        wheel_components_body_parts=json.dumps(parts(c,w['bi'],hw),ensure_ascii=False)))
   C=arr(m['T'][cal])
   for sp in (0,30,60,90,120,150):
      row=dict(lod=lod,wheel=w['label'],spin_deg=sp)
      for name,mask in [('tyre',tyre),('wheel_components',wheelpart)]:
        n,h=c.intersections(mask,C,g,0,0,math.radians(sp))
        row[name+'_caliper_pairs']=n
      spinrows.append(row)
   csvout('static_interference.csv',static)
   csvout('dynamic_envelope.csv',dyn)
   csvout('dynamic_samples.csv',samples)
   csvout('mechanical.csv',mech)
   csvout('wheel_caliper.csv',spinrows)
   print('done',lod,w['label'],flush=True)

def visible_profiles(cars):
 rows=[]
 for lod,c in cars.items():
  m=c.m
  for g,w in c.w.items():
   target=np.array([w['tx'],w['h'][1],w['h'][2]])
   im,ids,pr=view(c,(w['sign'],0,0),target=target,scale=600,w=840,h=840)
   H,W=ids.shape
   for ang in range(0,181,15):
      tyre_outer=None;paint_first=None;body_first=None
      for rr in np.arange(.20,.70,.001):
       p=[target[0],target[1]+rr*math.cos(math.radians(ang)),target[2]+rr*math.sin(math.radians(ang))]
       x,y=pr(p);x=min(W-1,max(0,int(x)));y=min(H-1,max(0,int(y)))
       i=int(ids[y,x])
       if i<0:continue
       if m['group'][i]==g and m['role'][i]==10:
          tyre_outer=float(rr)
       if paint_first is None and m['group'][i]==0 and m['role'][i]==1 and rr>=.30:
          # Require the painted surface to be on the outer side of this wheel.
          if w['sign']*m['T'][i,:,0].mean()>w['sign']*w['tx']:
             paint_first=float(rr)
      rows.append(dict(lod=lod,wheel=w['label'],angle_deg=ang,
        visible_tyre_outer_mm=mm(tyre_outer),
        visible_paint_radius_mm=mm(paint_first),
        visible_paint_gap_from_tyre_radius_mm=mm(None if paint_first is None else paint_first-w['R']),
        paint_height_above_ground_mm=mm(None if paint_first is None else w['h'][2]+paint_first*math.sin(math.radians(ang)))))
 csvout('visible_arch.csv',rows)

def format_checks(cars):
 out={}
 near=cars['near'].m
 for lod,c in cars.items():
  m=c.m;v=m['v'];T=m['T']
  area2=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)
  deg=area2<1e-10
  zero=np.all(v['normal']==0,axis=1)&(v['role']!=28)
  unique=np.unique(v['p'],axis=0)
  plate=v['role']==28
  result=dict(
   groups=sorted(np.unique(v['group']).astype(int).tolist()),
   header_ax_m=m['ax'].round(6).tolist(),
   header_z_equals_configured_radius=bool(abs(m['ax'][2]-.348)<1e-6),
   plate_vertices=int(plate.sum()),plate_triangles=int((m['role']==28).sum()),
   unique_positions=int(len(unique)),
   unique_records=int(len(np.unique(v,axis=0))) if False else int(len(set(m['b'][20+12*i:32+12*i] for i in range(len(v))))),
   degenerate_by_part=parts(c,np.flatnonzero(deg)),
   zero_normals_by_role={str(int(r)):int((zero&(v['role']==r)).sum()) for r in np.unique(v['role'][zero])},
   bad_indices=int(((m['idx']<0)|(m['idx']>=len(v))).sum()),
   bbox_change_from_near_mm=np.round(np.concatenate([m['p'].min(0)-near['p'].min(0),m['p'].max(0)-near['p'].max(0)])*1000,2).tolist(),
   role12_used=bool(np.any(v['role']==12)))
  out[lod]=result
 save('format.json',out)
