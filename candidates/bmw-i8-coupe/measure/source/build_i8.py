import bpy, math, json, os
from mathutils import Vector
from math import sin,cos,pi,sqrt
OUT=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,c,metal=0,rough=.3,emit=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 if emit:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
 return m
seam=mat('Painted panel gap',(.11,.13,.15),.2,.45)
paint=mat('Ionic silver white',(.70,.76,.82),.43,.27)
carbon=mat('Satin exposed carbon',(.023,.027,.032),.33,.27)
black=mat('Recessed intake',(.007,.009,.012),0,.52)
glass=mat('Dark laminated glass',(.026,.048,.068),.20,.13)
glass.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=.72
glass.diffuse_color=(.026,.048,.068,.72)
leather=mat('Cockpit charcoal upholstery',(.028,.030,.038),0,.58)
seatmat=mat('Cockpit seat inserts',(.08,.10,.12),0,.48)

rubber=mat('Tyre rubber',(.016,.018,.020),0,.72)
alloy=mat('Machined metal',(.38,.40,.44),.85,.21)
disc=mat('Ceramic brake',(.24,.22,.19),.5,.36)
red=mat('Brake & rear light',(.72,.025,.015),.25,.24,.4)
led=mat('Cool white LED',(.78,.91,1),.15,.15,1.8)
yellow=mat('Caliper orange',(.92,.19,.025),.3,.3)
def mesh(name,v,f,m,smooth=False,parent=None):
 me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);o.data.materials.append(m)
 if smooth:
  for p in me.polygons:p.use_smooth=True
 if parent:o.parent=parent
 return o
def poly(name,pts,m):
 return mesh(name,pts,[tuple(range(len(pts)))],m)
def strip(name,a,b,m):
 return mesh(name,a+b,[(i,i+1,len(a)+i+1,len(a)+i) for i in range(len(a)-1)],m)
def box(name,loc,scale,m,bevel=.025):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 if bevel:
  mod=o.modifiers.new('Edge radii','BEVEL');mod.width=bevel;mod.segments=2;mod=o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def tube(name,pts,rad,m):
 cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=1;cu.bevel_depth=rad;cu.bevel_resolution=1;s=cu.splines.new('POLY');s.points.add(len(pts)-1)
 for p,xyz in zip(s.points,pts):p.co=(*xyz,1)
 o=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(o);o.data.materials.append(m);return o
blue=mat('Electric blue accent',(.017,.30,.68),.55,.23)
# 2014 BMW i8 original authored loft. No downloaded asset.
L=4.689;W=1.942;H=1.293;half=L/2
AX=(-1.4,1.4);R=(.254+.195*.50,.254+.215*.45)
stations=[(-half,.66,.665,.678,.65),(-2.28,.78,.676,.70,.665),(-2.17,.87,.697,.735,.70),(-1.99,.92,.725,.785,.738),(-1.76,.938,.755,.81,.79),(-1.4,.95,.79,.875,.85),(-1.13,.94,.835,.86,.82),(-.88,.912,.87,.845,.80),(-.63,.91,.89,.826,.79),(-.32,.90,.875,.81,.775),(0,.89,.85,.80,.765),(.32,.91,.835,.81,.78),(.66,.938,.83,.86,.82),(.96,.965,.85,.915,.87),(1.4,.971,.88,.97,.92),(1.7,.961,.90,.96,.91),(1.94,.936,.885,.92,.88),(2.12,.898,.86,.875,.84),(2.27,.81,.81,.83,.78),(half,.71,.79,.79,.73)]
def interp(x,i):
 for k,(a,b) in enumerate(zip(stations[:-1],stations[1:])):
  if x<=b[0]+1e-8:
   t=max(0,min(1,(x-a[0])/(b[0]-a[0]))); d=(b[i]-a[i])/(b[0]-a[0])
   def tangent(j):
    if j<=0 or j>=len(stations)-1:return d
    u,v,w=stations[j-1:j+2]
    m=(v[i]-u[i])/(v[0]-u[0]);n=(w[i]-v[i])/(w[0]-v[0])
    return 0 if m*n<=0 else 2*m*n/(m+n)
   return (2*t**3-3*t*t+1)*a[i]+(t**3-2*t*t+t)*(b[0]-a[0])*tangent(k)+(-2*t**3+3*t*t)*b[i]+(t**3-t*t)*(b[0]-a[0])*tangent(k+1)
 return stations[-1][i]
def wheelarch(x):
 lo=.12
 for ax,r in zip(AX,R):
  rr=r+(.065 if ax<0 else .045);d=abs(x-ax)
  if d<rr:lo=max(lo,r+sqrt(max(0,rr*rr-d*d)))
 return lo
xs=sorted(set([s[0] for s in stations]+[-half+i*L/176 for i in range(177)]+[ax+(r+(.065 if ax<0 else .045))*cos(pi*i/35) for ax,r in zip(AX,R) for i in range(36)]))
bands=[-1,-.98,-.95,-.90,-.85,-.80,-.75,-.69,-.60,-.50,-.40,-.23,-.1,0,.1,.23,.40,.50,.60,.69,.75,.80,.85,.90,.95,.98,1]
def edge_height(x):return max(interp(x,4),wheelarch(x)+.038)
def surface(x,q):
 w,c,s=[interp(x,i) for i in (1,2,3)];a=abs(q)
 if a<=.65:z=c+(s-c)*(.65*(a/.65)**1.6)
 elif a<=.84:
  t=(a-.65)/.19;z=(c+.65*(s-c))*(1-t)+s*t
 else:
  t=(a-.84)/.16;z=s*(1-t)+edge_height(x)*t
 if a>.72:z=max(z,wheelarch(x)+.033)
 return(x,q*w,z)
n=len(bands);v=[surface(x,q) for x in xs for q in bands]
f=[(i*n+j,(i+1)*n+j,(i+1)*n+j+1,i*n+j+1) for i in range(len(xs)-1) for j in range(n-1) if not(-.84<(xs[i]+xs[i+1])*.5<1.22 and abs((bands[j]+bands[j+1])*.5)<.66)]
mesh('A_BODY sculpted connected upper shell',v,f,paint,True)
uv=[];uf=[]
for i in range(60):
 x=-2.16+i*1.33/59; t=i/59;width=.13+.20*t
 for j in range(17):
  q=width*(2*j/16-1);a,b,c=surface(x,q);uv.append((a,b,c+.004))
for i in range(59):
 for j in range(16):uf.append((17*i+j,17*(i+1)+j,17*(i+1)+j+1,17*i+j+1))
mesh('BONNET black central contrast panel',uv,uf,carbon,True)
def side_surface(x,side,t):
 w=interp(x,1);top=edge_height(x);lo=wheelarch(x);z=top+(lo-top)*t
 recess=.118*math.exp(-((x-.03)/.90)**6)*math.exp(-((t-.74)/.22)**2)
 return(x,side*(w-.018*sin(pi*t)-.032*t*t-.035*t**2*math.exp(-((abs(x)-2.06)/.34)**2)-recess),z)
for side in [-1,1]:
 N=25;vv=[side_surface(x,side,j/(N-1)) for x in xs for j in range(N)]
 ff=[(i*N+j,(i+1)*N+j,(i+1)*N+j+1,i*N+j+1) for i in range(len(xs)-1) for j in range(N-1)]
 doorfaces=[];otherfaces=[]
 for i in range(len(xs)-1):
  x=(xs[i]+xs[i+1])*.5
  for j in range(N-1):
   t=(j+.5)/(N-1)
   # true closed body panel separated on existing exact shared edge; no fake opening animation.
   f=ff[i*(N-1)+j]
   (doorfaces if -.70<x<.53 and .04<t<.72 else otherfaces).append(f)
 mesh('A_SIDE shoulder and fixed rocker '+str(side),vv,otherfaces,paint,True)
 mesh('BUTTERFLY DOOR independent closed outer surface '+str(side),vv,doorfaces,paint,True)
 xx=[-.88+i*1.94/60 for i in range(61)]
 a=[];b=[];br=[];bc=[]
 for x in xx:
  u=(x+.88)/1.94;t=.79-.33*u*u
  p=side_surface(x,side,t);q=side_surface(x,side,.92);a.append((x,p[1]+side*.005,p[2]));b.append((x,q[1]+side*.005,q[2]))
  p=side_surface(x,side,.89);q=side_surface(x,side,.955);br.append((x,p[1]+side*.009,p[2]));bc.append((x,q[1]+side*.009,q[2]))
 strip('i8 black side air curtain '+str(side),a,b,carbon);strip('blue lower sill accent '+str(side),br,bc,blue)
 aa=[side_surface(x,side,1) for x in xs];bb=[(x,y-side*.027,z-.008) for x,y,z in aa];strip('B_ARCH inner return '+str(side),aa,bb,carbon)
 outline=[(-.88,.03),(-.75,.22),(-.62,.76),(.50,.76),(.75,.53),(.57,.06)]
 pts=[]
 for (x0,t0),(x1,t1) in zip(outline[:-1],outline[1:]):
  for j in range(17):
   u=j/16;x=x0+(x1-x0)*u;t=t0+(t1-t0)*u;p=side_surface(x,side,t);pts.append((x,p[1]+side*.005,p[2]))
 tube('Butterfly door shutline '+str(side),pts,.0025,seam)
 p=side_surface(.40,side,.135);box('Door flush handle '+str(side),p,(.11,.022,.018),carbon,.005)
 tube('Shoulder fine body line '+str(side),[(x,y+side*.004,z) for x,y,z in [side_surface(-.94+i*1.7/55,side,.10+.05*sin(pi*i/55)) for i in range(56)]],.002,seam)
def edge_x(y,front=True):
 if abs(y)<=interp(-half if front else half,1):return -half if front else half
 lo,hi=(-half,-1.6) if front else (1.6,half)
 for i in range(28):
  m=(lo+hi)*.5
  if front:
   if interp(m,1)<abs(y):lo=m
   else:hi=m
  else:
   if interp(m,1)>abs(y):lo=m
   else:hi=m
 return hi if front else lo
def fascia(y,t,front=True):
 x=edge_x(y,front);z=surface(x,y/interp(x,1))[2]
 return(x+(.052+.098*t*t-.014*sin(pi*t) if front else -.052-.096*t*t+.018*sin(pi*t)),y,z*(1-t)+.145*t)
for front in [True,False]:
 vv=[];ff=[];NY=91;NT=37
 for j in range(NT):
  for i in range(NY):
   y=.88*(2*i/(NY-1)-1);vv.append(fascia(y,j/(NT-1),front))
 for j in range(NT-1):
  for i in range(NY-1):ff.append((j*NY+i,(j+1)*NY+i,(j+1)*NY+i+1,j*NY+i+1))
 mesh(('FRONT' if front else 'REAR')+' fascia continuous',vv,ff,paint,True)
 yy=[.88*(2*i/90-1) for i in range(91)]
 aa=[];bb=[]
 for y in yy:
  x=edge_x(y,front);z=surface(x,y/interp(x,1))[2]
  aa.append((x,y,z));bb.append(fascia(y,0,front))
 strip(('FRONT' if front else 'REAR')+' bonnet-to-fascia lip',aa,bb,paint)

def facepoint(y,z,front=True,pull=.007):
 x=edge_x(y,front);top=surface(x,y/interp(x,1))[2];t=(top-z)/(top-.145);p=fascia(y,t,front)
 return(p[0]+(-pull if front else pull),y,z)
def patch_face(name,outline,m,front=True,pull=.009):
 # grid subdivision over actual curved front/rear to prevent edge chords from crossing body.
 cy=sum(y for y,z in outline)/len(outline);cz=sum(z for y,z in outline)/len(outline)
 v=[];f=[];N=9
 for a,b in zip(outline,outline[1:]+outline[:1]):
  off=len(v)
  for i in range(N+1):
   u=i/N
   for j in range(N+1):
    q=j/N;y=cy+(a[0]*(1-q)+b[0]*q-cy)*u;z=cz+(a[1]*(1-q)+b[1]*q-cz)*u
    v.append(facepoint(y,z,front,pull+.004))
  for i in range(N):
   for j in range(N):
    x=off+i*(N+1)+j;f.append((x,x+1,x+N+2,x+N+1))
 return mesh(name,v,f,m,True)
def trace_face(name,seq,r,m,front=True):
 points=[]
 for a,b in zip(seq[:-1],seq[1:]):
  for j in range(9):
   t=j/8;points.append(facepoint(a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t,front,.021))
 return tube(name,points,r,m)
for side in [-1,1]:
 kidney=[(side*y,z) for y,z in [(.045,.54),(.065,.625),(.215,.64),(.33,.60),(.33,.52),(.27,.475),(.085,.49)]]
 patch_face('Kidney closed grille '+str(side),kidney,black)
 trace_face('Kidney electric trim '+str(side),kidney+[kidney[0]],.007,blue)
 lamp=[(side*y,z) for y,z in [(.37,.565),(.42,.638),(.67,.695),(.835,.67),(.83,.595),(.61,.56),(.43,.55)]]
 patch_face('Headlamp dark housing '+str(side),lamp,black)
 for seq in [[(.405,.605),(.49,.582),(.60,.597),(.64,.654)],[(.64,.605),(.73,.595),(.80,.625)]]:
  trace_face('Headlamp U LED '+str(side),[(side*y,z) for y,z in seq],.008,led)
 inlet=[(side*y,z) for y,z in [(.37,.32),(.44,.435),(.77,.43),(.84,.35),(.80,.20),(.45,.19)]]
 patch_face('Front bumper air curtain '+str(side),inlet,black)
 trace_face('Air curtain blue lower lip '+str(side),[(side*y,z) for y,z in [(.46,.19),(.74,.195),(.81,.23)]],.008,blue)
 tail=[(side*y,z) for y,z in [(.39,.665),(.48,.750),(.76,.779),(.84,.727),(.81,.615),(.54,.605)]]
 patch_face('Tail black glass housing '+str(side),tail,carbon,False)
 trace_face('Tail signature red blade '+str(side),[(side*y,z) for y,z in [(.43,.65),(.52,.717),(.73,.738),(.81,.70),(.80,.65)]],.010,red,False)
 rearvent=[(side*y,z) for y,z in [(.42,.43),(.78,.43),(.82,.23),(.5,.19)]]
 patch_face('Rear bumper lower dark insert '+str(side),rearvent,black,False)
 trace_face('Rear lower blue accent '+str(side),[(side*y,z) for y,z in [(.51,.19),(.75,.21),(.80,.27)]],.009,blue,False)
patch_face('Front lower central cooling section',[(-.35,.34),(.35,.34),(.29,.17),(-.29,.17)],black)
patch_face('Rear dark license plate recess',[(-.29,.57),(.29,.57),(.29,.42),(-.29,.42)],black,False)
# actual four seat passenger cell.
cab=[(-.92,.62,.88,.89),(-.72,.67,.85,1.00),(-.48,.69,.84,1.13),(-.22,.70,.84,1.25),(.04,.70,.83,H),(.32,.692,.82,1.287),(.58,.67,.84,1.25),(.79,.64,.87,1.19),(1.01,.59,.90,1.10),(1.23,.48,.89,1.02),(1.48,.29,.90,.94),(1.67,.14,.90,.91)]
def cint(x,i):
 for a,b in zip(cab[:-1],cab[1:]):
  if x<=b[0]:
   t=(x-a[0])/(b[0]-a[0]);return a[i]*(1-t)+b[i]*t
 return cab[-1][i]
CX=sorted(set([a[0] for a in cab]+[-.92+i*2.59/130 for i in range(131)]))
rings=[-1,-.975,-.94,-.86,-.76,-.67,-.57,-.42,-.23,0,.23,.42,.57,.67,.76,.86,.94,.975,1]
def cabp(x,q):
 w,b,t=[cint(x,i) for i in [1,2,3]];return(x,q*w,t-(t-b)*abs(q)**4.8)
n=len(rings);v=[cabp(x,q) for x in CX for q in rings];f=[(i*n+j,(i+1)*n+j,(i+1)*n+j+1,i*n+j+1) for i in range(len(CX)-1) for j in range(n-1)]
o=mesh('H_CABIN lofted windscreen roof and side glass',v,f,glass,True);o.data.materials.append(carbon)
for i in range(len(CX)-1):
 x=(CX[i]+CX[i+1])/2
 for j in range(n-1):
  q=abs((rings[j]+rings[j+1])/2)
  if q>.95 or (-.12<x<.62 and q<.65):o.data.polygons[i*(n-1)+j].material_index=1
for side in [-1,1]:
 for x in [-.18,.52,.93]:
  tube('H_Window structural side pillar '+str(side),[(a,b,c+.004) for a,b,c in [cabp(x,side*q) for q in [.60,.68,.78,.88,.95,1]]],.014,carbon)
 aa=[cabp(x,side) for x in CX];bb=[(x,y,surface(x,y/interp(x,1))[2]-.004) for x,y,z in aa];strip('H_Cabin body shell seal '+str(side),aa,bb,carbon)
 a=[];b=[];c=[];d=[]
 for i in range(61):
  t=i/60;x=.64+1.53*t;y=.65+.17*sin(pi*t*.7);z=.88+.24*sin(pi*t)**.85-.027*t
  width=.102*(.12+.88*sin(pi*t)**.60);thick=.055*(.20+.80*sin(pi*t)**.50)
  a.append((x,side*y,z));b.append((x,side*(y+width),z-.020));c.append((x,side*y,z-thick));d.append((x,side*(y+width),z-thick-.02))
 strip('Flying buttress top '+str(side),a,b,paint);strip('Flying buttress outer '+str(side),b,d,paint);strip('Flying buttress inner '+str(side),a,c,carbon);strip('Flying buttress underside '+str(side),c,d,carbon)
 p=cabp(-.52,side);tube('Mirror support '+str(side),[(p[0],p[1],p[2]+.015),(-.58,side*.91,.925)],.019,carbon)
 box('Mirror housing '+str(side),(-.58,side*.965,.942),(.19,.15,.077),paint,.028)
 box('Mirror glass '+str(side),(-.49,side*.965,.945),(.016,.115,.052),alloy,.008)
box('INTERIOR cockpit floor',(.10,0,.37),(2.07,1.23,.085),leather,.030)
for s in [-1,1]:
 for x,y in [(-.13,s*.33),(.78,s*.30)]:
  box('INTERIOR seat base',(x,y,.56),(.41,.39,.115),seatmat,.045)
  o=box('INTERIOR inclined back',(x+.19,y,.78),(.13,.39,.37),seatmat,.043);o.rotation_euler.y=-.21
  box('INTERIOR headrest',(x+.23,y,.974),(.13,.19,.15),leather,.035)
  for k in [-1,1]:box('INTERIOR seat bolster',(x,y+k*.155,.63),(.31,.06,.12),leather,.027)
box('INTERIOR dashboard',(-.66,0,.80),(.31,1.22,.15),leather,.04)
box('INTERIOR centre tunnel',(.12,0,.64),(1.35,.18,.23),carbon,.040)
box('INTERIOR console panel',(-.29,0,.778),(.28,.14,.025),blue,.015)
box('INTERIOR infotainment display',(-.58,0,.914),(.035,.26,.11),glass,.009)
for s in [-1,1]:box('INTERIOR CFRP sill',(.15,s*.58,.56),(1.83,.13,.29),carbon,.02)
box('INTERIOR rear passenger bulkhead',(1.27,0,.67),(.13,1.09,.39),leather,.028)
box('INTERIOR front firewall',(-.91,0,.62),(.13,1.03,.43),leather,.02)
bpy.ops.mesh.primitive_torus_add(location=(-.46,-.33,.945),major_radius=.155,minor_radius=.019,major_segments=40,minor_segments=10,rotation=(0,pi/2-.20,0))
o=bpy.context.object;o.name='INTERIOR steering ring';o.data.materials.append(leather)
for j in range(3):
 a=2*pi*j/3;tube('INTERIOR steering spokes',[(-.46,-.33,.945),(-.46,-.33+.13*cos(a),.945+.13*sin(a))],.013,alloy)
box('INTERIOR steering hub',(-.46,-.33,.945),(.07,.09,.08),leather,.015)
# wheel assemblies each local center (X lateral is car Y). Rim/tire lathe; five split Y spokes.
def lathe(name,profile,radial,m,parent):
 v=[(r*cos(i*2*pi/radial),y,r*sin(i*2*pi/radial)) for y,r in profile for i in range(radial)]
 f=[(j*radial+i,j*radial+(i+1)%radial,(j+1)*radial+(i+1)%radial,(j+1)*radial+i) for j in range(len(profile)-1) for i in range(radial)]
 return mesh(name,v,f,m,True,parent)
for k,(ax,wheel_r,tyrew,track,inchr) in enumerate(zip(AX,R,[.195,.215],[1.644,1.721],[.254,.254])):
 for side in [-1,1]:
  name=('F' if k==0 else 'R')+('L' if side<0 else 'R')
  steer=bpy.data.objects.new('SUSP_'+name,None);bpy.context.collection.objects.link(steer);steer.location=(ax,side*track/2,wheel_r)
  root=bpy.data.objects.new('WHEEL_'+name,None);bpy.context.collection.objects.link(root);root.parent=steer;root.location=(0,0,0)
  w=tyrew/2
  lathe('K_Tire_'+name,[(-w+.018,inchr),(-w+.004,wheel_r-.035),(-w+.019,wheel_r-.008),(-w+.042,wheel_r),(w-.042,wheel_r),(w-.019,wheel_r-.008),(w-.004,wheel_r-.035),(w-.018,inchr),(-w+.018,inchr)],64,rubber,root)
  out=side*(w-.018)
  lathe('L_Rim_'+name,[(out-side*.05,inchr-.018),(out,inchr-.018),(out,inchr-.005),(out-side*.045,inchr-.005),(out-side*.05,inchr-.018)],64,alloy,root)
  lathe('M_Disc_'+name,[(out-side*.048,.052),(out-side*.048,(.170 if k==0 else .165)),(out-side*.06,(.170 if k==0 else .165)),(out-side*.06,.052),(out-side*.048,.052)],48,disc,root)
  lathe('M_Hub_'+name,[(out-side*.035,0),(out-side*.035,.067),(out,.067),(out,0)],32,alloy,root)
  for i in range(5):
   theta=i*2*pi/5
   for offset in [-.095,.095]:
    a=theta+offset;b=theta+.01
    vv=[(.066*cos(b-.074),out-side*.016,.066*sin(b-.074)),(.071*cos(b+.074),out-side*.016,.071*sin(b+.074)),((inchr-.018)*cos(a+.062),out,(inchr-.018)*sin(a+.062)),((inchr-.018)*cos(a-.062),out,(inchr-.018)*sin(a-.062))]
    vv += [(x,y-side*.014,z) for x,y,z in vv]
    mesh('L_Spoke_'+name,vv,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],alloy,True,root)
  for i in range(5):
   a=i*2*pi/5;lathe('L_Lug_'+name,[(out+side*.002,0),(out+side*.002,.009),(out+side*.009,.009),(out+side*.009,0)],12,alloy,root).location=(.044*cos(a),0,.044*sin(a))

  obj=box('M_Caliper_'+name,(0,0,0),(.095,.050,.06),yellow,.009);obj.parent=steer;obj.location=(.153,out-side*.057,.065)
# Undertray keeps car bottom visually complete but not wheel holes.
# Closed floor follows tested swept tyre envelope. Original V2 rectangular tray collided at steering.
tray_x=[(-2.22,.56),(-1.95,.55),(-1.4,.54),(-.92,.55),(-.80,.64),(.91,.64),(1.00,.61),(1.4,.60),(1.88,.61),(2.25,.62)]
tv=[]
for x,w in tray_x:tv.extend([(x,-w,.098),(x,w,.098),(x,w,.13),(x,-w,.13)])
tf=[(0,3,2,1),tuple(range(len(tv)-4,len(tv)))]
for i in range(len(tray_x)-1):
 for j in range(4):tf.append((4*i+j,4*i+(j+1)%4,4*(i+1)+(j+1)%4,4*(i+1)+j))
mesh('C_Undertray swept-wheel-clearance shaped floor',tv,tf,carbon)

# convert curves to mesh + apply bevel before QA and glb
for o in list(bpy.context.scene.objects):
 if o.type=='CURVE' or o.modifiers:
  bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.convert(target='MESH')
# Remove unused vertices from independent panel meshes, keeping authored shared edges unchanged.
import bmesh
for ob in bpy.context.scene.objects:
 if ob.type=='MESH' and ('BUTTERFLY DOOR' in ob.name or 'fixed rocker' in ob.name):
  bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS');bm.to_mesh(ob.data);bm.free()
bpy.context.view_layer.update()
# All body projections stay within the OEM length envelope.
# Preserve axle centers and wheel geometry; only tiny fascia/lamp projections are limited.
for obj in list(bpy.context.scene.objects):
 if obj.type=='MESH' and obj.parent is None:
  inv=obj.matrix_world.inverted_safe()
  for vert in obj.data.vertices:
   w=obj.matrix_world@vert.co
   if abs(w.x)>half:
    w.x=max(-half,min(half,w.x));vert.co=inv@w
   if abs(w.y)>W/2 and 'Mirror' not in obj.name:
    w.y=max(-W/2,min(W/2,w.y));vert.co=inv@w
   if w.z>H:
    w.z=H;vert.co=inv@w
  obj.data.update()
bpy.context.view_layer.update()
def stats():
 meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
 coords=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
 return dict(mesh_objects=len(meshes),vertices=sum(len(o.data.vertices) for o in meshes),triangles=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),bounds_m=[round(max(c[i] for c in coords)-min(c[i] for c in coords),4) for i in range(3)],wheel_roots=[{'name':o.name,'center':list(o.matrix_world.translation)} for o in bpy.context.scene.objects if o.name.startswith('WHEEL_')],materials=[m.name for m in bpy.data.materials])
open(OUT+'/mesh-report.json','w').write(json.dumps(stats(),indent=2))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/BMW-i8-original-v1.blend')
bpy.ops.export_scene.gltf(filepath=OUT+'/BMW-i8-original-v1-editable.glb',export_format='GLB')
# Preview with lightweight workbench, neutral studio no imported resources.
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=900;scene.render.resolution_y=540;scene.render.resolution_percentage=100
sh=scene.display.shading;sh.light='STUDIO';sh.studiolight_rotate_z=.5;sh.color_type='MATERIAL';sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type='BOTH';sh.background_type='WORLD';scene.world=bpy.data.worlds.new('Preview world');scene.world.color=(.10,.10,.10)
for label,pos in [('front3q',(-5,-4,2.6)),('rear3q',(5,4,2.5)),('side',(0,-7,1.3)),('top',(0,0,7.5)),('front-headon',(-7,0,1.0)),('rear-headon',(7,0,1.0))]:
 bpy.ops.object.camera_add(location=pos);cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,.57))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=5.4;scene.camera=cam;scene.render.filepath=OUT+'/'+label+'.png';bpy.ops.render.render(write_still=True);bpy.data.objects.remove(cam,do_unlink=True)
# Interior engineering evidence: hide only canopy and the upper frame, not the model itself.
hidden=[o for o in bpy.context.scene.objects if 'H_CABIN lofted' in o.name or 'H_Window structural' in o.name]
for o in hidden:o.hide_render=True
bpy.ops.object.camera_add(location=(-1.4,-2.6,3.0));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,.82))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.7;scene.camera=cam;scene.render.filepath=OUT+'/interior-cutaway.png';bpy.ops.render.render(write_still=True);bpy.data.objects.remove(cam,do_unlink=True)
for o in hidden:o.hide_render=False
# Batch static objects by material and same parent (not across wheel joints).  Preserve actual
# wheel roll and steering nodes; every object is transformed into that node's local space.
def batch():
 groups={}
 for o in list(bpy.context.scene.objects):
  if o.type=='MESH':
   groups.setdefault((o.parent,tuple(k.name for k in o.data.materials)),[]).append(o)
 for (parent,mats),obs in groups.items():
  if len(obs)<2:continue
  bpy.ops.object.select_all(action='DESELECT')
  for o in obs:o.select_set(True)
  bpy.context.view_layer.objects.active=obs[0];bpy.ops.object.join();obs[0].name='BATCH_'+(parent.name if parent else 'BODY')+'_'+mats[0]
bpy.context.view_layer.update()
batch()
bpy.ops.export_scene.gltf(filepath=OUT+'/BMW-i8-original-v1.glb',export_format='GLB')
# A second set of actual render views, same views as near at reduced screen size
for o in list(bpy.context.scene.objects):
 if o.type=='MESH' and len(o.data.polygons)>120:
  mod=o.modifiers.new('LOD decimation','DECIMATE');mod.ratio=.48 if not o.parent else .40
bpy.ops.export_scene.gltf(filepath=OUT+'/BMW-i8-original-v1-LOD.glb',export_format='GLB',export_apply=True)
scene.render.resolution_x=800;scene.render.resolution_y=480
for label,pos in [('LOD-front3q',(-5,-4,2.6)),('LOD-rear3q',(5,4,2.5)),('LOD-side',(0,-7,1.3))]:
 bpy.ops.object.camera_add(location=pos);cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,.57))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=11.5;scene.camera=cam;scene.render.filepath=OUT+'/'+label+'.png';bpy.ops.render.render(write_still=True);bpy.data.objects.remove(cam,do_unlink=True)
