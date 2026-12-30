
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { double x,y,z; } P;

static int clip(const P *in,int n,P *out,int axis,double bound,int sign){
 int m=0;
 for(int i=0;i<n;i++){
  P a=in[i],b=in[(i+1)%n];
  double av=axis==0?a.x:a.y, bv=axis==0?b.x:b.y;
  int ia=sign*(av-bound)>=0, ib=sign*(bv-bound)>=0;
  if(ia) out[m++]=a;
  if(ia!=ib){
   double t=(bound-av)/(bv-av);
   out[m++]=(P){a.x+t*(b.x-a.x),a.y+t*(b.y-a.y),a.z+t*(b.z-a.z)};
  }
 }
 return m;
}

static int local_clip(const double *t,const double *h,double yaw,double lo,double hi,P *poly){
 double c=cos(yaw),s=sin(yaw);
 P a[16],b[16];
 double mn=1e30,mx=-1e30;
 for(int k=0;k<3;k++){
  double dx=t[3*k]-h[0],dy=t[3*k+1]-h[1];
  a[k]=(P){c*dx+s*dy,-s*dx+c*dy,t[3*k+2]-h[2]};
  if(a[k].x<mn)mn=a[k].x;
  if(a[k].x>mx)mx=a[k].x;
 }
 if(mx<lo||mn>hi)return 0;
 int n=clip(a,3,b,0,lo,1); if(n<=0)return 0;
 return clip(b,n,poly,0,hi,-1);
}

/* Consecutive intersection intervals [out[2*i], out[2*i+1]] of wheel-centre
   vertical offsets for each triangle against a finite solid cylinder.
   Each convex triangle gives one contiguous interval. */
void intervals(int nt,const double *T,const double *h,double yaw,double lo,double hi,double R,
               double *out,double *contact){
 for(int i=0;i<nt;i++){
  out[2*i]=1e30;out[2*i+1]=-1e30;
  P a[16],b[16],p[16];
  int n=local_clip(T+9*i,h,yaw,lo,hi,a);
  if(!n)continue;
  n=clip(a,n,b,1,-R,1);if(!n)continue;
  n=clip(b,n,p,1,R,-1);if(!n)continue;
  double lower=1e30,upper=-1e30;
  P pl=p[0],pu=p[0];
  for(int k=0;k<n;k++){
   P u=p[k],v=p[(k+1)%n];
   double dy=v.y-u.y,dz=v.z-u.z;
   double ts[3]={0,-1,-1};
   if(fabs(dy)>1e-15){
    double yc=R*fabs(dz)/hypot(dy,dz);
    double t1=( yc-u.y)/dy,t2=(-yc-u.y)/dy;
    if(t1>0&&t1<1)ts[1]=t1;
    if(t2>0&&t2<1)ts[2]=t2;
   }
   for(int q=0;q<3;q++)if(ts[q]>=0){
    double t=ts[q];
    P w={u.x+t*(v.x-u.x),u.y+t*dy,u.z+t*dz};
    double rr=sqrt(fmax(0,R*R-w.y*w.y));
    if(w.z-rr<lower){lower=w.z-rr;pl=w;}
    if(w.z+rr>upper){upper=w.z+rr;pu=w;}
   }
  }
  out[2*i]=lower;out[2*i+1]=upper;
  double c=cos(yaw),s=sin(yaw);
  contact[6*i]=h[0]+c*pl.x-s*pl.y;
  contact[6*i+1]=h[1]+s*pl.x+c*pl.y;
  contact[6*i+2]=h[2]+pl.z;
  contact[6*i+3]=h[0]+c*pu.x-s*pu.y;
  contact[6*i+4]=h[1]+s*pu.x+c*pu.y;
  contact[6*i+5]=h[2]+pu.z;
 }
}

static double radial_dist(const P *p,int n,double *yy,double *zz){
 double best=1e30;
 int crossing=0;
 for(int i=0;i<n;i++){
  P a=p[i],b=p[(i+1)%n];
  double dy=b.y-a.y,dz=b.z-a.z,l=dy*dy+dz*dz;
  double t=l>0?fmax(0,fmin(1,-(a.y*dy+a.z*dz)/l)):0;
  double y=a.y+t*dy,z=a.z+t*dz,d=hypot(y,z);
  if(d<best){best=d;*yy=y;*zz=z;}
  if((a.z>0)!=(b.z>0)){
   double cy=a.y+(0-a.z)*dy/dz;
   if(cy>0)crossing++;
  }
 }
 if(n>=3&&(crossing%2)){*yy=0;*zz=0;return 0;}
 return best;
}

/* Radial signed clearance restricted to the tyre's axial slab (same definition
   as arch-report). Negative values are radial penetration depth. */
double radial_clearance(int nt,const double *T,const double *h,double yaw,double lo,double hi,double R,int *idx){
 double best=1e30;*idx=-1;
 double c=cos(yaw),s=sin(yaw);
 for(int i=0;i<nt;i++){
  P p[16];
  int n=local_clip(T+9*i,h,yaw,lo,hi,p);
  if(!n)continue;
  double y,z,d=radial_dist(p,n,&y,&z)-R;
  if(d<best){best=d;*idx=i;}
 }
 (void)c;(void)s;
 return best;
}

/* Exact 2D ray cast in planes x=constant: first radial hit from the hub.
   planes are engine X coordinates; angles: 0 rear, 90 up, 180 front. */
void rays(int nt,const double *T,const double *h,int np,const double *planes,int na,const double *angles,
          double *dist,int *idx,int *planeidx){
 for(int a=0;a<na;a++){dist[a]=1e30;idx[a]=-1;planeidx[a]=-1;}
 for(int i=0;i<nt;i++){
  const double *t=T+9*i;
  double xmin=fmin(t[0],fmin(t[3],t[6])),xmax=fmax(t[0],fmax(t[3],t[6]));
  for(int p=0;p<np;p++){
   double x=planes[p];
   if(x<xmin||x>xmax)continue;
   double ys[3],zs[3];int n=0;
   for(int k=0;k<3;k++){
    int l=(k+1)%3;
    double x0=t[3*k]-x,x1=t[3*l]-x;
    if(fabs(x0)<1e-12){ys[n]=t[3*k+1]-h[1];zs[n]=t[3*k+2]-h[2];n++;}
    if((x0<0&&x1>0)||(x0>0&&x1<0)){
     double f=x0/(x0-x1);
     ys[n]=t[3*k+1]+f*(t[3*l+1]-t[3*k+1])-h[1];
     zs[n]=t[3*k+2]+f*(t[3*l+2]-t[3*k+2])-h[2];n++;
    }
   }
   if(n<2)continue;
   for(int u=0;u<n;u++)for(int v=u+1;v<n;v++){
    double ey=ys[v]-ys[u],ez=zs[v]-zs[u];
    for(int a=0;a<na;a++){
     double dy=cos(angles[a]),dz=sin(angles[a]);
     double det=dy*(-ez)-(-ey)*dz;
     if(fabs(det)<1e-15)continue;
     double r=(ys[u]*(-ez)-(-ey)*zs[u])/det;
     double f=(dy*zs[u]-dz*ys[u])/det;
     if(r>=0&&f>=-1e-9&&f<=1+1e-9&&r<dist[a]){dist[a]=r;idx[a]=i;planeidx[a]=p;}
    }
   }
  }
 }
}

/* Distance from point to triangle. */
static double dot(P a,P b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static P sub(P a,P b){return(P){a.x-b.x,a.y-b.y,a.z-b.z};}
static P add(P a,P b,double s){return(P){a.x+s*b.x,a.y+s*b.y,a.z+s*b.z};}
static double segdist(P p,P a,P b){
 P ab=sub(b,a);double l=dot(ab,ab);
 double t=l>0?fmax(0,fmin(1,dot(sub(p,a),ab)/l)):0;
 P d=sub(p,add(a,ab,t));return sqrt(dot(d,d));
}
double point_tri(P p,const double *t){
 P a={t[0],t[1],t[2]},b={t[3],t[4],t[5]},c={t[6],t[7],t[8]};
 P ab=sub(b,a),ac=sub(c,a);
 P n={ab.y*ac.z-ab.z*ac.y,ab.z*ac.x-ab.x*ac.z,ab.x*ac.y-ab.y*ac.x};
 double nn=dot(n,n);
 double best=fmin(segdist(p,a,b),fmin(segdist(p,b,c),segdist(p,c,a)));
 if(nn<1e-24)return best;
 double sd=dot(sub(p,a),n)/nn;
 P q=add(p,n,-sd);
 P aq=sub(q,a);
 double d00=dot(ab,ab),d01=dot(ab,ac),d11=dot(ac,ac),d20=dot(aq,ab),d21=dot(aq,ac);
 double den=d00*d11-d01*d01;
 if(fabs(den)<1e-30)return best;
 double v=(d11*d20-d01*d21)/den,w=(d00*d21-d01*d20)/den;
 if(v>=-1e-9&&w>=-1e-9&&v+w<=1+1e-9)return fmin(best,fabs(sd)*sqrt(nn));
 return best;
}

void nearest(int nt,const double *T,const double *point,int *idx,double *distance){
 P p={point[0],point[1],point[2]};
 double best=1e30;*idx=-1;
 for(int i=0;i<nt;i++){
  const double *t=T+9*i;
  double x=0,y=1e30;
  (void)y;
  double a[3]={p.x,p.y,p.z};
  for(int k=0;k<3;k++){
   double lo=fmin(t[k],fmin(t[3+k],t[6+k])),hi=fmax(t[k],fmax(t[3+k],t[6+k]));
   double d=a[k]<lo?lo-a[k]:a[k]>hi?a[k]-hi:0;
   x+=d*d;
  }
  if(x>=best*best)continue;
  double d=point_tri(p,t);
  if(d<best){best=d;*idx=i;}
 }
 *distance=best;
}

/* Orthographic side projection: first intersection of radial rays with painted body. */
void projected(int nt,const double *T,const double *h,double sign,int na,const double *angles,double *dist,int *idx){
 for(int a=0;a<na;a++){dist[a]=1e30;idx[a]=-1;}
 for(int i=0;i<nt;i++){
  const double *t=T+9*i;
  double cx=(t[0]+t[3]+t[6])/3;
  if(sign*cx<=0)continue;
  double ys[3],zs[3];
  for(int k=0;k<3;k++){ys[k]=t[3*k+1]-h[1];zs[k]=t[3*k+2]-h[2];}
  if(fmin(ys[0],fmin(ys[1],ys[2]))>.8||fmax(ys[0],fmax(ys[1],ys[2]))<-.8||
     fmax(zs[0],fmax(zs[1],zs[2]))<0||fmin(zs[0],fmin(zs[1],zs[2]))>.8)continue;
  for(int k=0;k<3;k++){
   int l=(k+1)%3;
   double ey=ys[l]-ys[k],ez=zs[l]-zs[k];
   for(int a=0;a<na;a++){
    double dy=cos(angles[a]),dz=sin(angles[a]);
    double det=-dy*ez+ey*dz;
    if(fabs(det)<1e-15)continue;
    double r=(-ys[k]*ez+ey*zs[k])/det;
    double f=(dy*zs[k]-dz*ys[k])/det;
    if(r>=0&&f>=-1e-9&&f<=1+1e-9&&r<dist[a]){dist[a]=r;idx[a]=i;}
   }
  }
 }
}
