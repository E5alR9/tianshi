/* Single-threaded cylinder sweep. Same clipping and radial test as arch_sweep.py. */
#include <math.h>
#include <stdlib.h>

typedef struct { double x,y,z; } P;

static int clip(const P *a,int n,P *b,double x,double s) {
 int m=0;
 for(int i=0;i<n;i++){
  P p=a[i],q=a[(i+1)%n];
  int ip=s*(p.x-x)>=-1e-12, iq=s*(q.x-x)>=-1e-12;
  if(ip)b[m++]=p;
  if(ip!=iq){
   double t=(x-p.x)/(q.x-p.x);
   b[m++] = (P){p.x+t*(q.x-p.x),p.y+t*(q.y-p.y),p.z+t*(q.z-p.z)};
  }
 }
 return m;
}
static double tri(const P *a,double b,double hw,double R){
 double xmin=fmin(a[0].x,fmin(a[1].x,a[2].x));
 double xmax=fmax(a[0].x,fmax(a[1].x,a[2].x));
 if(xmin>hw || xmax< -hw)return 1e9;
 P p[8],q[8];
 for(int i=0;i<3;i++){p[i]=a[i];p[i].z-=b;}
 int n=clip(p,3,q,-hw,1); if(n<3)return 1e9;
 n=clip(q,n,p,hw,-1); if(n<3)return 1e9;
 double dist=1e9,area=0;int pos=0,neg=0;
 for(int i=0;i<n;i++){
  double y=p[i].y,z=p[i].z;
  double yy=p[(i+1)%n].y,zz=p[(i+1)%n].z;
  double dy=yy-y,dz=zz-z;
  double cr=dy*(-z)-dz*(-y);
  if(cr>1e-10)pos=1;if(cr< -1e-10)neg=1;
  double den=dy*dy+dz*dz;if(den<1e-30)den=1e-30;
  double t=-(y*dy+z*dz)/den;if(t<0)t=0;if(t>1)t=1;
  double d=hypot(y+t*dy,z+t*dz);if(d<dist)dist=d;
  area+=y*zz-z*yy;
 }
 if(!(pos&&neg)&&fabs(area)>1e-12)dist=0;
 return dist-R;
}
void sweep(const double *T,int n,double hx,double hy,double hz,double yaw,
           double hw,double R,const double *bumps,int nb,double *out,int *idx){
 P *a=malloc(sizeof(P)*3*(n>0?n:1));
 double *yl=malloc(sizeof(double)*(n>0?n:1));
 double *zmin=malloc(sizeof(double)*(n>0?n:1));
 double *zmax=malloc(sizeof(double)*(n>0?n:1));
 double c=cos(yaw),s=sin(yaw);int m=0;
 int *map=malloc(sizeof(int)*(n>0?n:1));
 for(int i=0;i<n;i++){
  double x0=1e9,x1=-1e9,y0=1e9,y1=-1e9,z0=1e9,z1=-1e9;
  for(int j=0;j<3;j++){
   const double *v=T+9*i+3*j;
   double dx=v[0]-hx,dy=v[1]-hy;
   P p={c*dx+s*dy,-s*dx+c*dy,v[2]-hz};
   a[3*m+j]=p;
   x0=fmin(x0,p.x);x1=fmax(x1,p.x);
   y0=fmin(y0,p.y);y1=fmax(y1,p.y);
   z0=fmin(z0,p.z);z1=fmax(z1,p.z);
  }
  if(x0<=hw && x1>=-hw){
   yl[m]=fmax(0,fmax(y0,-y1));zmin[m]=z0;zmax[m]=z1;map[m]=i;m++;
  }
 }
 for(int k=0;k<nb;k++){
  double best=1e9,b=bumps[k];int bi=-1;
  for(int i=0;i<m;i++){
   double zl=fmax(0,fmax(zmin[i]-b,b-zmax[i]));
   double bound=hypot(yl[i],zl)-R;
   if(bound>best)continue;
   double d=tri(a+3*i,b,hw,R);
   if(d<best){best=d;bi=map[i];}
  }
  out[k]=best;idx[k]=bi;
 }
 free(a);free(yl);free(zmin);free(zmax);free(map);
}
