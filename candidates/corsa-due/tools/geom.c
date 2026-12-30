
#include <math.h>
#include <stdlib.h>
#include <string.h>

static int clip(const double *in,int n,double *out,double x,int sg){
 int k=0;
 for(int i=0;i<n;i++){
  const double *a=in+3*i,*b=in+3*((i+1)%n);
  int ia=sg*(a[0]-x)>=-1e-12, ib=sg*(b[0]-x)>=-1e-12;
  if(ia){memcpy(out+3*k,a,3*sizeof(double));k++;}
  if(ia!=ib){
   double t=(x-a[0])/(b[0]-a[0]);
   for(int j=0;j<3;j++)out[3*k+j]=a[j]+t*(b[j]-a[j]);
   k++;
  }
 }
 return k;
}

/* Transform world-body points into the wheel's rest frame.
 P = pivotX,pivotY,pivotZ, yaw, compression, spin. */
static void inv(const double *p,const double *q,double *o){
 double dx=p[0]-q[0],dy=p[1]-q[1],dz=p[2]-q[2]-q[4];
 double c=cos(q[3]),s=sin(q[3]);
 double x=c*dx+s*dy,y=-s*dx+c*dy;
 double cs=cos(q[5]),ss=sin(q[5]);
 o[0]=x+q[0];
 o[1]=cs*y+ss*dz+q[1];
 o[2]=-ss*y+cs*dz+q[2];
}

/* Cyl = xlo,xhi,y,z,radius. Returns radial clearance inside the tyre's axial slab. */
void cylinder(const double *T,int n,const double *q,const double *cy,double *out,int *unused){
 (void)unused;
 for(int i=0;i<n;i++){
  double a[12][3],b[12][3];
  for(int k=0;k<3;k++)inv(T+9*i+3*k,q,a[k]);
  int m=clip(&a[0][0],3,&b[0][0],cy[0],1);
  if(m)m=clip(&b[0][0],m,&a[0][0],cy[1],-1);
  if(!m){out[i]=1e9;continue;}
  double best=1e9;int pos=0,neg=0;double area=0;
  for(int k=0;k<m;k++){
   double y=a[k][1]-cy[2],z=a[k][2]-cy[3];
   double yy=a[(k+1)%m][1]-cy[2],zz=a[(k+1)%m][2]-cy[3];
   double dy=yy-y,dz=zz-z;
   double cr=dy*(-z)-dz*(-y);
   if(cr>1e-12)pos=1;
   if(cr< -1e-12)neg=1;
   area+=y*zz-z*yy;
   double den=dy*dy+dz*dz;
   double t=den>1e-30?-(y*dy+z*dz)/den:0;
   t=fmin(1,fmax(0,t));
   double d=hypot(y+t*dy,z+t*dz);
   if(d<best)best=d;
  }
  if(!(pos&&neg)&&fabs(area)>1e-12)best=0;
  out[i]=best-cy[4];
 }
}

static double dot(const double*a,const double*b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
static void sub(const double*a,const double*b,double*o){for(int i=0;i<3;i++)o[i]=b[i]-a[i];}
static void cross(const double*a,const double*b,double*o){
 o[0]=a[1]*b[2]-a[2]*b[1];o[1]=a[2]*b[0]-a[0]*b[2];o[2]=a[0]*b[1]-a[1]*b[0];
}
static int separated(const double*a,const double*b,double*axis){
 double l=sqrt(dot(axis,axis));if(l<1e-12)return 0;
 for(int i=0;i<3;i++)axis[i]/=l;
 double amin=1e9,amax=-1e9,bmin=1e9,bmax=-1e9;
 for(int i=0;i<3;i++){
  double x=dot(axis,a+3*i),y=dot(axis,b+3*i);
  if(x<amin)amin=x;if(x>amax)amax=x;
  if(y<bmin)bmin=y;if(y>bmax)bmax=y;
 }
 return amax<bmin-1e-8 || bmax<amin-1e-8;
}
static int intersect(const double*a,const double*b){
 double ea[3][3],eb[3][3],na[3],nb[3],ax[3];
 for(int i=0;i<3;i++){
  sub(a+3*i,a+3*((i+1)%3),ea[i]);
  sub(b+3*i,b+3*((i+1)%3),eb[i]);
 }
 cross(ea[0],ea[1],na);cross(eb[0],eb[1],nb);
 memcpy(ax,na,sizeof ax);if(separated(a,b,ax))return 0;
 memcpy(ax,nb,sizeof ax);if(separated(a,b,ax))return 0;
 for(int i=0;i<3;i++)for(int j=0;j<3;j++){
  cross(ea[i],eb[j],ax);if(separated(a,b,ax))return 0;
 }
 for(int i=0;i<3;i++){
  cross(na,ea[i],ax);if(separated(a,b,ax))return 0;
  cross(nb,eb[i],ax);if(separated(a,b,ax))return 0;
 }
 return 1;
}

/* A is the moving assembly; B is geometry in A's rest frame or fixed frame.
 B is transformed by q unless fixed!=0... if fixed!=0, q still applies.
 Output hit counts per B triangle. Returns total intersecting pairs. */
int triangles(const double*A,int na,const double*B,int nb,const double*q,int transform,int*hits,int*ahits){
 double (*bb)[9]=malloc(sizeof(double)*9*(nb>0?nb:1));
 double (*bl)[3]=malloc(sizeof(double)*3*(nb>0?nb:1));
 double (*bh)[3]=malloc(sizeof(double)*3*(nb>0?nb:1));
 double al[3]={1e9,1e9,1e9},ah[3]={-1e9,-1e9,-1e9};
 for(int i=0;i<na;i++)for(int k=0;k<9;k++){
  int j=k%3;double v=A[9*i+k];if(v<al[j])al[j]=v;if(v>ah[j])ah[j]=v;
 }
 for(int j=0;j<nb;j++){
  hits[j]=0;
  for(int d=0;d<3;d++){bl[j][d]=1e9;bh[j][d]=-1e9;}
  int ok=1;
  for(int k=0;k<3;k++){
   if(transform)inv(B+9*j+3*k,q,bb[j]+3*k);
   else memcpy(bb[j]+3*k,B+9*j+3*k,3*sizeof(double));
   for(int d=0;d<3;d++){
    double v=bb[j][3*k+d];if(v<bl[j][d])bl[j][d]=v;if(v>bh[j][d])bh[j][d]=v;
   }
  }
  for(int d=0;d<3;d++)if(bh[j][d]<al[d]-1e-8||bl[j][d]>ah[d]+1e-8)ok=0;
  if(!ok)bl[j][0]=2e9;
 }
 /* Filter B to overlapping set. */
 int *list=malloc(sizeof(int)*(nb>0?nb:1)),m=0;
 for(int j=0;j<nb;j++)if(bl[j][0]<1e9)list[m++]=j;
 int total=0;
 for(int i=0;i<na;i++){
  if(ahits)ahits[i]=0;
  double lo[3]={1e9,1e9,1e9},hi[3]={-1e9,-1e9,-1e9};
  for(int k=0;k<9;k++){int d=k%3;double v=A[9*i+k];if(v<lo[d])lo[d]=v;if(v>hi[d])hi[d]=v;}
  for(int z=0;z<m;z++){
   int j=list[z];
   if(bh[j][0]<lo[0]-1e-8||bl[j][0]>hi[0]+1e-8||
      bh[j][1]<lo[1]-1e-8||bl[j][1]>hi[1]+1e-8||
      bh[j][2]<lo[2]-1e-8||bl[j][2]>hi[2]+1e-8)continue;
   if(intersect(A+9*i,bb[j])){hits[j]++;if(ahits)ahits[i]++;total++;}
  }
 }
 free(bb);free(bl);free(bh);free(list);
 return total;
}

/* Orthographic z-buffer renderer. UVZ is projected x,y,depth per vertex. */
void render(const double*P,const unsigned char*C,int n,int w,int h,unsigned char*img,double*zb,int*ids,const int*groups){
 for(int i=0;i<n;i++){
  const double*a=P+9*i,*b=a+3,*c=a+6;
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
   if(z<zb[k]){
    zb[k]=z;for(int d=0;d<3;d++)img[3*k+d]=C[3*i+d];
    if(ids)ids[k]=groups?groups[i]:i;
   }
  }
 }
}
