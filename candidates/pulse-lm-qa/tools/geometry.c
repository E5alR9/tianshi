// Single-threaded CPU geometry kernel. Cylinder test follows arch-report/tools/arch_sweep.py.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef struct { double x,y,z; } V;
static V sub(V a,V b){return (V){a.x-b.x,a.y-b.y,a.z-b.z};}
static double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static V cross(V a,V b){return (V){a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static V ld(const double *p){return (V){p[0],p[1],p[2]};}

static int clip(const V *in,int n,V *out,double x,double sign){
 int k=0;
 for(int i=0;i<n;i++){
  V a=in[i],b=in[(i+1)%n];
  int ia=sign*(a.x-x)>=-1e-12,ib=sign*(b.x-x)>=-1e-12;
  if(ia)out[k++]=a;
  if(ia!=ib){double t=(x-a.x)/(b.x-a.x);out[k++]=(V){x,a.y+t*(b.y-a.y),a.z+t*(b.z-a.z)};}
 }
 return k;
}
static double radial(const V *p,int n,double shift){
 double dist=1e9,area=0;int pos=0,neg=0;
 for(int i=0;i<n;i++){
  double y=p[i].y,z=p[i].z-shift,yy=p[(i+1)%n].y,zz=p[(i+1)%n].z-shift;
  double cr=y*zz-z*yy;
  if(cr>1e-10)pos=1; if(cr< -1e-10)neg=1;
  double dy=yy-y,dz=zz-z,den=dy*dy+dz*dz;
  double t=den>1e-30?-(y*dy+z*dz)/den:0;
  if(t<0)t=0;if(t>1)t=1;
  double ey=y+t*dy,ez=z+t*dz,d2=ey*ey+ez*ez;
  if(d2<dist)dist=d2;
  area+=y*zz-z*yy;
 }
 return (!(pos&&neg)&&fabs(area)>1e-12)?0:sqrt(dist);
}

// Inverse of coach.vert steering: engine wheel rotation x'=c*x-s*y, y'=s*x+c*y.
static int local_clip(const double *t,double px,double py,double pz,double yaw,double off,double halfw,V *poly){
 double c=cos(yaw),s=sin(yaw);V a[8],b[8];
 double lo=1e9,hi=-1e9;
 for(int k=0;k<3;k++){
  double dx=t[3*k]-px,dy=t[3*k+1]-py;
  a[k]=(V){c*dx+s*dy-off,-s*dx+c*dy,t[3*k+2]-pz};
  if(a[k].x<lo)lo=a[k].x;if(a[k].x>hi)hi=a[k].x;
 }
 if(lo>halfw||hi< -halfw)return 0;
 int n=clip(a,3,b,-halfw,1);if(n<3)return 0;
 n=clip(b,n,poly,halfw,-1);return n>=3?n:0;
}

typedef struct {V p[8];int n,idx;double yl,ylo,yhi,zlo,zhi;} Poly;

// For each pose compute radial clearance. hits is optional per-triangle output for the
// pose specified by hit_pose: stores each triangle's clearance or 1e9.
void cylinder_eval(const double *T,int nb,double px,double py,double pz,double yaw,
 double off,double halfw,double R,int nsteps,const double *bumps,
 double *out,int *outidx,int hit_pose,double *hits){
 Poly *polys=malloc(sizeof(Poly)*(nb>0?nb:1));int np=0;
 double lim=R+0.40;
 for(int i=0;i<nb;i++){
  if(hits)hits[i]=1e9;
  Poly q;q.n=local_clip(T+9*i,px,py,pz,yaw,off,halfw,q.p);
  if(!q.n)continue;
  q.idx=i;q.ylo=q.zlo=1e9;q.yhi=q.zhi=-1e9;
  for(int k=0;k<q.n;k++){
   q.ylo=fmin(q.ylo,q.p[k].y);q.yhi=fmax(q.yhi,q.p[k].y);
   q.zlo=fmin(q.zlo,q.p[k].z);q.zhi=fmax(q.zhi,q.p[k].z);
  }
  q.yl=fmax(0,fmax(q.ylo,-q.yhi));
  if(hits&&hit_pose>=0){
   if(q.yl<=R+0.02){
    double zl=fmax(0,fmax(q.zlo-bumps[hit_pose],bumps[hit_pose]-q.zhi));
    if(hypot(q.yl,zl)<=R+0.02)hits[i]=radial(q.p,q.n,bumps[hit_pose])-R;
   }
  }
  if(q.yl<=lim)polys[np++]=q;
 }
 for(int j=0;j<nsteps;j++){
  double b=bumps[j],best=1e9;int bi=-1;
  for(int i=0;i<np;i++){
   Poly *q=&polys[i];
   double zl=fmax(0,fmax(q->zlo-b,b-q->zhi));
   double lb=q->yl*q->yl+zl*zl;
   double cutoff=fmin(best,0.30)+R;
   if(cutoff<0)cutoff=0;
   if(lb>=cutoff*cutoff)continue;
   double d=radial(q->p,q->n,b)-R;
   if(d<best){best=d;bi=q->idx;}
  }
  // Values above 0.30 m are capped; only smaller clearances are relevant here.
  out[j]=best;outidx[j]=bi;
 }
 free(polys);
}

// Exact section: intersect triangles with plane x=plane, return closest intersection
// along radial rays from (hy,hz). Angles: 0 rear (+Y), 90 up, 180 front (-Y).
void section_rays(const double *T,int nb,double plane,double hy,double hz,
 int na,const double *angles,double *dist,int *ids){
 for(int a=0;a<na;a++){dist[a]=1e9;ids[a]=-1;}
 for(int i=0;i<nb;i++){
  const double *t=T+9*i;
  double lo=fmin(t[0],fmin(t[3],t[6])),hi=fmax(t[0],fmax(t[3],t[6]));
  if(plane<lo||plane>hi)continue;
  double y0=fmin(t[4],fmin(t[1],t[7])),y1=fmax(t[4],fmax(t[1],t[7]));
  double z0=fmin(t[5],fmin(t[2],t[8])),z1=fmax(t[5],fmax(t[2],t[8]));
  if(y1<hy-.85||y0>hy+.85||z1<hz-.85||z0>hz-.85)continue;
  double seg[6][2];int ns=0;
  for(int e=0;e<3;e++){
   V a=ld(t+3*e),b=ld(t+3*((e+1)%3));
   if((a.x<=plane&&b.x>=plane)||(b.x<=plane&&a.x>=plane)){
    if(fabs(b.x-a.x)<1e-12){
     seg[ns][0]=a.y-hy;seg[ns++][1]=a.z-hz;
     seg[ns][0]=b.y-hy;seg[ns++][1]=b.z-hz;
    }else{
     double u=(plane-a.x)/(b.x-a.x);
     seg[ns][0]=a.y+u*(b.y-a.y)-hy;seg[ns++][1]=a.z+u*(b.z-a.z)-hz;
    }
   }
   if(ns>=5)break;
  }
  if(ns<2)continue;
  for(int u=0;u<ns;u++)for(int v=u+1;v<ns;v++){
   double sy=seg[u][0],sz=seg[u][1],ey=seg[v][0]-sy,ez=seg[v][1]-sz;
   for(int a=0;a<na;a++){
    double dy=cos(angles[a]),dz=sin(angles[a]);
    double den=-dy*ez+ey*dz;
    if(fabs(den)<1e-12)continue;
    // r*d = s + q*e
    double r=(sy*ez-sz*ey)/(dy*ez-dz*ey);
    double q=(sy*dz-sz*dy)/(dy*ez-dz*ey);
    if(r>=0&&q>=-1e-9&&q<=1+1e-9&&r<dist[a]){dist[a]=r;ids[a]=i;}
   }
  }
 }
}

static int separated(V axis,const V *a,const V *b){
 if(dot(axis,axis)<1e-20)return 0;
 double amin=dot(a[0],axis),amax=amin,bmin=dot(b[0],axis),bmax=bmin;
 for(int k=1;k<3;k++){
  double x=dot(a[k],axis),y=dot(b[k],axis);
  amin=fmin(amin,x);amax=fmax(amax,x);bmin=fmin(bmin,y);bmax=fmax(bmax,y);
 }
 return amax<bmin-1e-9||bmax<amin-1e-9;
}
static int tri_intersect(const V *a,const V *b){
 V ea[3],eb[3];
 for(int k=0;k<3;k++){ea[k]=sub(a[(k+1)%3],a[k]);eb[k]=sub(b[(k+1)%3],b[k]);}
 V na=cross(ea[0],ea[1]),nb=cross(eb[0],eb[1]);
 if(separated(na,a,b)||separated(nb,a,b))return 0;
 for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(separated(cross(ea[i],eb[j]),a,b))return 0;
 // In-plane axes are needed for coplanar triangles.
 V nn=cross(na,nb);
 if(dot(nn,nn)<=1e-12*(dot(na,na)*dot(nb,nb))+1e-30){
  for(int i=0;i<3;i++)if(separated(cross(na,ea[i]),a,b))return 0;
 }
 return 1;
}

// Broad phase uses bounding boxes of B. Optional mask records B triangles hit.
int mesh_intersect(const double *A,int na,const double *B,int nb,const double *Bbounds,
 int *mask,int *amask){
 double alo[3]={1e9,1e9,1e9},ahi[3]={-1e9,-1e9,-1e9};
 for(int i=0;i<na;i++)for(int k=0;k<3;k++)for(int c=0;c<3;c++){
  double x=A[9*i+3*k+c];alo[c]=fmin(alo[c],x);ahi[c]=fmax(ahi[c],x);
 }
 int count=0;
 for(int j=0;j<nb;j++){
  const double *bb=Bbounds+6*j;
  if(bb[3]<alo[0]||bb[0]>ahi[0]||bb[4]<alo[1]||bb[1]>ahi[1]||bb[5]<alo[2]||bb[2]>ahi[2])continue;
  V b[3]={ld(B+9*j),ld(B+9*j+3),ld(B+9*j+6)};
  for(int i=0;i<na;i++){
   const double *p=A+9*i;int reject=0;
   for(int c=0;c<3;c++){
    double lo=fmin(p[c],fmin(p[3+c],p[6+c])),hi=fmax(p[c],fmax(p[3+c],p[6+c]));
    if(hi<bb[c]||lo>bb[3+c]){reject=1;break;}
   }
   if(reject)continue;
   V a[3]={ld(p),ld(p+3),ld(p+6)};
   if(tri_intersect(a,b)){
    count++;if(mask)mask[j]++;if(amask)amask[i]++;
   }
  }
 }
 return count;
}

// Count surface crossings along a ray (Moller-Trumbore), used for containment tests.
void ray_counts(const double *P,int np,const double *T,int nb,int *counts){
 V d={0.931,0.238,0.276};
 for(int i=0;i<np;i++)counts[i]=0;
 for(int j=0;j<nb;j++){
  V a=ld(T+9*j),b=ld(T+9*j+3),c=ld(T+9*j+6);
  V e1=sub(b,a),e2=sub(c,a),h=cross(d,e2);
  double det=dot(e1,h);if(fabs(det)<1e-14)continue;
  double inv=1/det;
  for(int i=0;i<np;i++){
   V s=sub(ld(P+3*i),a);
   double u=inv*dot(s,h);if(u<0||u>1)continue;
   V q=cross(s,e1);double v=inv*dot(d,q);if(v<0||u+v>1)continue;
   double t=inv*dot(e2,q);
   if(t>1e-8)counts[i]++;
  }
 }
}

// Lightweight orthographic z-buffer renderer. screen coordinates are preprojected.
void raster(const double *S,const double *C,int n,int w,int h,unsigned char *img,double *zb){
 for(int i=0;i<n;i++){
  const double *a=S+9*i,*b=a+3,*c=a+6;
  double den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
  if(fabs(den)<1e-12)continue;
  int x0=(int)floor(fmin(a[0],fmin(b[0],c[0]))),x1=(int)ceil(fmax(a[0],fmax(b[0],c[0])));
  int y0=(int)floor(fmin(a[1],fmin(b[1],c[1]))),y1=(int)ceil(fmax(a[1],fmax(b[1],c[1])));
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=w)x1=w-1;if(y1>=h)y1=h-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   double px=x+.5,py=y+.5;
   double u=((b[1]-c[1])*(px-c[0])+(c[0]-b[0])*(py-c[1]))/den;
   double v=((c[1]-a[1])*(px-c[0])+(a[0]-c[0])*(py-c[1]))/den;
   double t=1-u-v;
   if(u< -1e-9||v< -1e-9||t< -1e-9)continue;
   double z=u*a[2]+v*b[2]+t*c[2];int k=y*w+x;
   if(z>zb[k]){zb[k]=z;for(int q=0;q<3;q++)img[3*k+q]=(unsigned char)C[3*i+q];}
  }
 }
}
