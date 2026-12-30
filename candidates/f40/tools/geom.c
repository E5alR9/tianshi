// Lightweight geometry tests for F40 QA. Coordinates: x axial, y longitudinal, z up.
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct { double x,y,z; } V;
static V sub(V a,V b){V c={a.x-b.x,a.y-b.y,a.z-b.z};return c;}
static double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static V cross(V a,V b){V c={a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};return c;}
static double mn(double a,double b){return a<b?a:b;}
static double mx(double a,double b){return a>b?a:b;}

static int clip(V *in,int n,V *out,int axis,double bound,double sign){
 int m=0;
 if(n==0)return 0;
 for(int i=0;i<n;i++){
  V a=in[i],b=in[(i+1)%n];
  double av=axis==0?a.x:a.y, bv=axis==0?b.x:b.y;
  double da=sign*(av-bound),db=sign*(bv-bound);
  int ia=da>=0, ib=db>=0;
  if(ia)out[m++]=a;
  if(ia!=ib){
   double t=da/(da-db);
   V c={a.x+t*(b.x-a.x),a.y+t*(b.y-a.y),a.z+t*(b.z-a.z)};
   out[m++]=c;
  }
 }
 return m;
}
static int tri_clip(const V *t,int axis,double lo,double hi,V *out){
 V a[32],b[32];
 a[0]=t[0];a[1]=t[1];a[2]=t[2];
 int n=clip(a,3,b,axis,lo,1);
 n=clip(b,n,a,axis,hi,-1);
 for(int i=0;i<n;i++)out[i]=a[i];
 return n;
}
static V local(const double *p,double hx,double hy,double hz,double c,double s){
 double dx=p[0]-hx,dy=p[1]-hy;
 V v={c*dx+s*dy,-s*dx+c*dy,p[2]-hz};
 return v;
}
static double radial(V *p,int n){
 if(n<=0)return 1e9;
 double best=1e9,area=0; int pos=0,neg=0;
 for(int i=0;i<n;i++){
  V a=p[i],b=p[(i+1)%n];
  double dy=b.y-a.y,dz=b.z-a.z,ll=dy*dy+dz*dz;
  double t=ll>0?-(a.y*dy+a.z*dz)/ll:0;
  t=mn(1,mx(0,t));
  double y=a.y+t*dy,z=a.z+t*dz;
  best=mn(best,hypot(y,z));
  double cr=a.y*dz-a.z*(dy);
  // cross product between a and b to determine winding around origin
  cr=a.y*b.z-a.z*b.y;
  area+=cr;
  if(cr>1e-12)pos=1;
  if(cr< -1e-12)neg=1;
 }
 if(n>=3 && !(pos&&neg) && fabs(area)>1e-12)return 0;
 return best;
}

// For each triangle: first upward and downward travel until contact, and current radial clearance.
// out = [up, down, clearance, contact_x_up, contact_y_up, contact_z_up]
// Travel = -1 means already intersecting at rest; 1e9 means no contact.
static double travel(V *t,double hw,double R,double sign){
 V q[32],p[32];
 int n=tri_clip(t,0,-hw,hw,q);
 if(!n)return 1e9;
 n=clip(q,n,p,1,-R,1);
 // clip may return a sequence; clip other side
 n=clip(p,n,q,1,R,-1);
 double best=1e9;
 V cand[128]; int nc=0;
 for(int i=0;i<n;i++){
  V a=q[i],b=q[(i+1)%n];
  cand[nc++]=a;
  double dy=b.y-a.y,dz=b.z-a.z,l=hypot(dy,dz);
  if(l>1e-15){
   double yy=fabs(dz)*R/l;
   for(int k=-1;k<=1;k+=2){
    if(fabs(dy)>1e-15){
     double u=(k*yy-a.y)/dy;
     if(u>0&&u<1){V c={a.x+u*(b.x-a.x),a.y+u*dy,a.z+u*dz};cand[nc++]=c;}
    }
   }
  }
 }
 for(int i=0;i<nc;i++){
  V c=cand[i];
  double zz=sign*c.z;
  double h=sqrt(mx(0,R*R-c.y*c.y));
  if(zz>=0)best=mn(best,mx(0,zz-h));
 }
 return best;
}

void cylinder(const double *T,int n,double hx,double hy,double hz,double yaw,double hw,double R,double *out){
 double c=cos(yaw),s=sin(yaw);
 for(int i=0;i<n;i++){
  V t[3],p[32];
  for(int j=0;j<3;j++)t[j]=local(T+i*9+j*3,hx,hy,hz,c,s);
  double *o=out+i*3;
  double xl=mn(t[0].x,mn(t[1].x,t[2].x)),xh=mx(t[0].x,mx(t[1].x,t[2].x));
  o[0]=1e9;o[1]=1e9;o[2]=1e9;
  if(xh < -hw || xl > hw)continue;
  int m=tri_clip(t,0,-hw,hw,p);
  if(!m)continue;
  o[2]=radial(p,m)-R;
  if(o[2]<=1e-9){o[0]=-1;o[1]=-1;continue;}
  o[0]=travel(t,hw,R,1);
  o[1]=travel(t,hw,R,-1);
 }
}

// Separating axis test, including coplanar axes in the triangle plane.
static int separated(V ax,const V *a,const V *b){
 double l=dot(ax,ax);
 if(l<1e-24)return 0;
 double inv=1/sqrt(l);
 double a0=dot(ax,a[0])*inv,a1=a0,b0=dot(ax,b[0])*inv,b1=b0;
 for(int i=1;i<3;i++){
  double x=dot(ax,a[i])*inv,y=dot(ax,b[i])*inv;
  a0=mn(a0,x);a1=mx(a1,x);b0=mn(b0,y);b1=mx(b1,y);
 }
 const double e=1e-8;
 return a1<b0-e || b1<a0-e;
}
static int intersect(const V *a,const V *b){
 V ea[3],eb[3];
 for(int i=0;i<3;i++){ea[i]=sub(a[(i+1)%3],a[i]);eb[i]=sub(b[(i+1)%3],b[i]);}
 V na=cross(ea[0],ea[1]),nb=cross(eb[0],eb[1]);
 if(separated(na,a,b)||separated(nb,a,b))return 0;
 for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(separated(cross(ea[i],eb[j]),a,b))return 0;
 // coplanar in-plane edge normals
 for(int i=0;i<3;i++){
  if(separated(cross(na,ea[i]),a,b))return 0;
  if(separated(cross(nb,eb[i]),a,b))return 0;
 }
 return 1;
}
static void load(V *v,const double *p){for(int j=0;j<3;j++){v[j].x=p[j*3];v[j].y=p[j*3+1];v[j].z=p[j*3+2];}}

// Count intersecting pairs. Optional per-B histogram.
int intersections(const double *A,int na,const double *B,int nb,const double *bounds,int *hist){
 double lo[3]={1e9,1e9,1e9},hi[3]={-1e9,-1e9,-1e9};
 for(int i=0;i<na;i++)for(int j=0;j<3;j++)for(int k=0;k<3;k++){
  double x=A[i*9+j*3+k];lo[k]=mn(lo[k],x);hi[k]=mx(hi[k],x);
 }
 int count=0;
 for(int j=0;j<nb;j++){
  const double *bb=bounds+j*6;
  if(bb[3]<lo[0]-1e-8||bb[0]>hi[0]+1e-8||bb[4]<lo[1]-1e-8||bb[1]>hi[1]+1e-8||bb[5]<lo[2]-1e-8||bb[2]>hi[2]+1e-8)continue;
  V vb[3];load(vb,B+j*9);
  for(int i=0;i<na;i++){
   const double *a=A+i*9;int skip=0;
   for(int k=0;k<3&&!skip;k++){
    double l=mn(a[k],mn(a[3+k],a[6+k])),h=mx(a[k],mx(a[3+k],a[6+k]));
    if(h<bb[k]-1e-8||l>bb[3+k]+1e-8)skip=1;
   }
   if(skip)continue;
   V va[3];load(va,a);
   if(intersect(va,vb)){count++;if(hist)hist[j]++;}
  }
 }
 return count;
}

// Cast rays from (hx,hy,hz) in the yz plane at fixed x?
// Each ray is given by origin and direction.
// Returns nearest nonnegative hit distance, and nearest paint hit via paint mask.
void rays(const double *T,int n,const double *O,const double *D,int nr,const int *labels,int mask,double *dist,int *hit){
 for(int r=0;r<nr;r++){dist[r]=1e9;hit[r]=-1;}
 for(int i=0;i<n;i++){
  if(mask>=0 && !labels[i])continue;
  V a={T[i*9],T[i*9+1],T[i*9+2]};
  V b={T[i*9+3],T[i*9+4],T[i*9+5]};
  V c={T[i*9+6],T[i*9+7],T[i*9+8]};
  V e1=sub(b,a),e2=sub(c,a);
  for(int r=0;r<nr;r++){
   V d={D[r*3],D[r*3+1],D[r*3+2]},o={O[r*3],O[r*3+1],O[r*3+2]};
   V p=cross(d,e2);double det=dot(e1,p);
   if(fabs(det)<1e-12)continue;
   double inv=1/det;V s=sub(o,a);
   double u=dot(s,p)*inv;if(u< -1e-9||u>1+1e-9)continue;
   V q=cross(s,e1);double v=dot(d,q)*inv;
   if(v< -1e-9||u+v>1+1e-9)continue;
   double t=dot(e2,q)*inv;
   if(t>=0&&t<dist[r]){dist[r]=t;hit[r]=i;}
  }
 }
}

// Render orthographic z-buffer image.
void render(const double *T,const double *C,int n,int w,int h,unsigned char *img,double *zb){
 for(int i=0;i<n;i++){
  const double *p=T+i*9;
  double area=(p[3]-p[0])*(p[7]-p[1])-(p[4]-p[1])*(p[6]-p[0]);
  if(fabs(area)<1e-12)continue;
  int x0=(int)floor(mx(0,mn(p[0],mn(p[3],p[6])))),x1=(int)ceil(mn(w-1,mx(p[0],mx(p[3],p[6]))));
  int y0=(int)floor(mx(0,mn(p[1],mn(p[4],p[7])))),y1=(int)ceil(mn(h-1,mx(p[1],mx(p[4],p[7]))));
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   double px=x+.5,py=y+.5;
   double u=((px-p[0])*(p[7]-p[1])-(py-p[1])*(p[6]-p[0]))/area;
   double v=((p[3]-p[0])*(py-p[1])-(p[4]-p[1])*(px-p[0]))/area;
   if(u<0||v<0||u+v>1)continue;
   double z=p[2]+u*(p[5]-p[2])+v*(p[8]-p[2]);
   int k=y*w+x;
   if(z<zb[k]){
    zb[k]=z;
    for(int j=0;j<3;j++)img[k*3+j]=(unsigned char)C[i*3+j];
   }
  }
 }
}
