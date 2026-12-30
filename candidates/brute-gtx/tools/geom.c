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


// BVH acceleration, exact triangle distance (surface-to-surface).
typedef struct {double lo[3],hi[3];int left,right,start,count;} Node;
typedef struct {double *T;int n,*ids;Node *nodes;int used,cap;} Tree;

static double dotv(V a){return dot(a,a);}
static V add(V a,V b){V c={a.x+b.x,a.y+b.y,a.z+b.z};return c;}
static V mul(V a,double s){V c={a.x*s,a.y*s,a.z*s};return c;}
static double clamp01(double x){return mx(0,mn(1,x));}

static double point_seg2(V p,V a,V b){
 V d=sub(b,a);double l=dot(d,d);
 double t=l>1e-30?clamp01(dot(sub(p,a),d)/l):0;
 return dotv(sub(p,add(a,mul(d,t))));
}
static double point_tri2(V p,const V *t){
 V a=t[0],b=t[1],c=t[2],ab=sub(b,a),ac=sub(c,a),n=cross(ab,ac);
 if(dot(n,n)<1e-24)return mn(point_seg2(p,a,b),mn(point_seg2(p,b,c),point_seg2(p,c,a)));
 V ap=sub(p,a);
 double d1=dot(ab,ap),d2=dot(ac,ap);
 if(d1<=0&&d2<=0)return dot(ap,ap);
 V bp=sub(p,b);double d3=dot(ab,bp),d4=dot(ac,bp);
 if(d3>=0&&d4<=d3)return dot(bp,bp);
 double vc=d1*d4-d3*d2;
 if(vc<=0&&d1>=0&&d3<=0){double v=d1/(d1-d3);return dotv(sub(p,add(a,mul(ab,v))));}
 V cp=sub(p,c);double d5=dot(ab,cp),d6=dot(ac,cp);
 if(d6>=0&&d5<=d6)return dot(cp,cp);
 double vb=d5*d2-d1*d6;
 if(vb<=0&&d2>=0&&d6<=0){double w=d2/(d2-d6);return dotv(sub(p,add(a,mul(ac,w))));}
 double va=d3*d6-d5*d4;
 if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0){double w=(d4-d3)/((d4-d3)+(d5-d6));return dotv(sub(p,add(b,mul(sub(c,b),w))));}
 double den=va+vb+vc;
 if(fabs(den)<1e-30)return mn(point_seg2(p,a,b),mn(point_seg2(p,b,c),point_seg2(p,c,a)));
 double v=vb/den,w=vc/den;
 return dotv(sub(p,add(a,add(mul(ab,v),mul(ac,w)))));
}
static double seg_seg2(V p1,V q1,V p2,V q2){
 V d1=sub(q1,p1),d2=sub(q2,p2),r=sub(p1,p2);
 double a=dot(d1,d1),e=dot(d2,d2),f=dot(d2,r),s,t;
 if(a<=1e-24&&e<=1e-24)return dot(r,r);
 if(a<=1e-24)return point_seg2(p1,p2,q2);
 if(e<=1e-24)return point_seg2(p2,p1,q1);
 double c=dot(d1,r),b=dot(d1,d2),den=a*e-b*b;
 s=den>1e-24?clamp01((b*f-c*e)/den):0;
 t=(b*s+f)/e;
 if(t<0){t=0;s=clamp01(-c/a);}
 else if(t>1){t=1;s=clamp01((b-c)/a);}
 return dotv(sub(add(p1,mul(d1,s)),add(p2,mul(d2,t))));
}
static double tri_dist2(const V *a,const V *b){
 double d=1e30;
 for(int i=0;i<3;i++){
  d=mn(d,point_tri2(a[i],b));d=mn(d,point_tri2(b[i],a));
  for(int j=0;j<3;j++)d=mn(d,seg_seg2(a[i],a[(i+1)%3],b[j],b[(j+1)%3]));
 }
 return d;
}
static double centroid(const Tree *tr,int i,int k){const double *p=tr->T+i*9;return p[k]+p[k+3]+p[k+6];}

static int build_node(Tree *tr,int start,int end){
 int id=tr->used++;Node *nd=&tr->nodes[id];
 for(int k=0;k<3;k++){nd->lo[k]=1e9;nd->hi[k]=-1e9;}
 double clo[3]={1e9,1e9,1e9},chi[3]={-1e9,-1e9,-1e9};
 for(int j=start;j<end;j++){
  int i=tr->ids[j];
  for(int k=0;k<3;k++){
   for(int v=0;v<3;v++){double x=tr->T[i*9+v*3+k];nd->lo[k]=mn(nd->lo[k],x);nd->hi[k]=mx(nd->hi[k],x);}
   double c=centroid(tr,i,k);clo[k]=mn(clo[k],c);chi[k]=mx(chi[k],c);
  }
 }
 nd->start=start;nd->count=end-start;nd->left=nd->right=-1;
 if(end-start<=4)return id;
 int axis=0;for(int k=1;k<3;k++)if(chi[k]-clo[k]>chi[axis]-clo[axis])axis=k;
 int mid=(start+end)/2;
 // Partition at the centroid midpoint; fall back to median-like quickselect if unbalanced.
 int l=start,r=end-1;double split=(clo[axis]+chi[axis])*.5;
 while(l<=r){
  if(centroid(tr,tr->ids[l],axis)<split)l++;
  else {int tmp=tr->ids[l];tr->ids[l]=tr->ids[r];tr->ids[r]=tmp;r--;}
 }
 if(l-start<(end-start)/5||end-l<(end-start)/5){
  int lo=start,hi=end-1;
  while(lo<hi){
   double pivot=centroid(tr,tr->ids[(lo+hi)/2],axis);
   int i=lo,j=hi;
   while(i<=j){
    while(centroid(tr,tr->ids[i],axis)<pivot)i++;
    while(centroid(tr,tr->ids[j],axis)>pivot)j--;
    if(i<=j){int tmp=tr->ids[i];tr->ids[i]=tr->ids[j];tr->ids[j]=tmp;i++;j--;}
   }
   if(mid<=j)hi=j;else if(mid>=i)lo=i;else break;
  }
  l=mid;
 }
 int left=build_node(tr,start,l),right=build_node(tr,l,end);
 tr->nodes[id].left=left;tr->nodes[id].right=right;tr->nodes[id].count=0;
 return id;
}
void *tree_new(const double *T,int n){
 Tree *tr=calloc(1,sizeof(Tree));tr->n=n;
 tr->T=malloc(sizeof(double)*(n? n*9:1));tr->ids=malloc(sizeof(int)*(n?n:1));
 tr->nodes=malloc(sizeof(Node)*(2*n+1));
 if(n)memcpy(tr->T,T,sizeof(double)*n*9);
 for(int i=0;i<n;i++)tr->ids[i]=i;
 if(n)build_node(tr,0,n);
 return tr;
}
void tree_free(Tree *tr){free(tr->T);free(tr->ids);free(tr->nodes);free(tr);}
static double box2(const double *lo,const double *hi,const Node *n){
 double d=0;
 for(int k=0;k<3;k++){
  double x=n->lo[k]-hi[k],y=lo[k]-n->hi[k];
  if(x>0)d+=x*x;else if(y>0)d+=y*y;
 }
 return d;
}
// out: [intersection pairs, minimum distance, closest B index, first intersecting B index]
void tree_query(Tree *tr,const double *A,int n,int *hist,int wantDist,double cap,double *out){
 out[0]=0;out[1]=cap;out[2]=-1;out[3]=-1;
 if(!tr->n||!n)return;
 double best=cap*cap;
 int stack[256];
 for(int i=0;i<n;i++){
  double lo[3]={1e9,1e9,1e9},hi[3]={-1e9,-1e9,-1e9};
  for(int v=0;v<3;v++)for(int k=0;k<3;k++){double x=A[i*9+v*3+k];lo[k]=mn(lo[k],x);hi[k]=mx(hi[k],x);}
  V va[3];load(va,A+i*9);
  int sp=0;stack[sp++]=0;
  while(sp){
   Node *nd=&tr->nodes[stack[--sp]];
   double bd=box2(lo,hi,nd);
   double lim=wantDist?best:1e-16;
   if(bd>lim+1e-16)continue;
   if(!wantDist){
    int overlap=1;for(int k=0;k<3;k++)if(nd->hi[k]<lo[k]-1e-8||nd->lo[k]>hi[k]+1e-8)overlap=0;
    if(!overlap)continue;
   }
   if(nd->count){
    for(int j=0;j<nd->count;j++){
     int id=tr->ids[nd->start+j];const double *b=tr->T+id*9;
     Node bb;for(int k=0;k<3;k++){bb.lo[k]=mn(b[k],mn(b[k+3],b[k+6]));bb.hi[k]=mx(b[k],mx(b[k+3],b[k+6]));}
     double td=box2(lo,hi,&bb);
     if(td>(wantDist?best:0)+1e-16)continue;
     int overlap=1;for(int k=0;k<3;k++)if(bb.hi[k]<lo[k]-1e-8||bb.lo[k]>hi[k]+1e-8)overlap=0;
     V vb[3];load(vb,b);
     if(overlap&&intersect(va,vb)){
       out[0]++;if(hist)hist[id]++;
       if(out[3]<0)out[3]=id;
       if(wantDist){best=0;out[2]=id;wantDist=0;}
       continue;
     }
     if(wantDist){
       double d=tri_dist2(va,vb);
       if(d<best){best=d;out[2]=id;}
     }
    }
   }else{
    int l=nd->left,r=nd->right;
    if(wantDist&&box2(lo,hi,&tr->nodes[l])<box2(lo,hi,&tr->nodes[r])){int tmp=l;l=r;r=tmp;}
    stack[sp++]=l;stack[sp++]=r;
   }
  }
 }
 if(out[0]>0&&cap>0){
   // Preserve callers that only request intersections.
 }
 if(out[2]>=0)out[1]=sqrt(best);
}
