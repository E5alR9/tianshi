// Read-only BVH mesh intersection and Euclidean distance tests.
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef struct {double x,y,z;} V;
static V add(V a,V b){return (V){a.x+b.x,a.y+b.y,a.z+b.z};}
static V sub(V a,V b){return (V){a.x-b.x,a.y-b.y,a.z-b.z};}
static V mul(V a,double s){return (V){a.x*s,a.y*s,a.z*s};}
static double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static V cross(V a,V b){return (V){a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
static double mn(double a,double b){return a<b?a:b;}
static double mx(double a,double b){return a>b?a:b;}
static double cl(double a,double l,double h){return a<l?l:a>h?h:a;}
static double ax(V a,int k){return k==0?a.x:k==1?a.y:a.z;}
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
