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
static V vmin(V a,V b){return (V){mn(a.x,b.x),mn(a.y,b.y),mn(a.z,b.z)};}
static V vmax(V a,V b){return (V){mx(a.x,b.x),mx(a.y,b.y),mx(a.z,b.z)};}

typedef struct {V lo,hi;int left,right,start,count;} Node;
typedef struct {int n,nn;V (*t)[3];int *order;Node *nodes;} Tree;

static int qs(const void *a,const void *b);
static _Thread_local Tree *sortTree;
static _Thread_local int sortAxis;
static double center(Tree *T,int i,int k){return (ax(T->t[i][0],k)+ax(T->t[i][1],k)+ax(T->t[i][2],k))/3;}
static int qs(const void *a,const void *b){
 int i=*(const int*)a,j=*(const int*)b;
 double d=center(sortTree,i,sortAxis)-center(sortTree,j,sortAxis);
 return d<0?-1:d>0?1:i-j;
}
static int build(Tree*T,int s,int n){
 int id=T->nn++;
 T->nodes[id]=(Node){{1e9,1e9,1e9},{-1e9,-1e9,-1e9},-1,-1,s,n};
 for(int i=s;i<s+n;i++)for(int k=0;k<3;k++){
  V p=T->t[T->order[i]][k];
  T->nodes[id].lo=vmin(T->nodes[id].lo,p);T->nodes[id].hi=vmax(T->nodes[id].hi,p);
 }
 if(n<=6)return id;
 V e=sub(T->nodes[id].hi,T->nodes[id].lo);
 sortTree=T;sortAxis=e.x>=e.y&&e.x>=e.z?0:e.y>=e.z?1:2;
 qsort(T->order+s,n,sizeof(int),qs);
 int h=n/2;T->nodes[id].count=0;
 int l=build(T,s,h),r=build(T,s+h,n-h);
 T->nodes[id].left=l;T->nodes[id].right=r;
 return id;
}
void *tree_new(const double*p,int n){
 Tree*T=calloc(1,sizeof(Tree));T->n=n;
 T->t=malloc(sizeof(V)*3*(n+1));memcpy(T->t,p,sizeof(V)*3*n);
 T->order=malloc(sizeof(int)*(n+1));T->nodes=malloc(sizeof(Node)*(2*n+2));
 for(int i=0;i<n;i++)T->order[i]=i;
 if(n)build(T,0,n);
 return T;
}
void tree_free(void*p){Tree*T=p;if(T){free(T->t);free(T->order);free(T->nodes);free(T);}}

typedef struct {double m[9];V t;} X;
static V xp(const X*x,V p){return (V){
 x->m[0]*p.x+x->m[1]*p.y+x->m[2]*p.z+x->t.x,
 x->m[3]*p.x+x->m[4]*p.y+x->m[5]*p.z+x->t.y,
 x->m[6]*p.x+x->m[7]*p.y+x->m[8]*p.z+x->t.z};}
static V rotated(const X*x,V p){return sub(xp(x,p),x->t);}

static double boxdist2(V al,V ah,V bl,V bh){
 double x=mx(0,mx(al.x-bh.x,bl.x-ah.x));
 double y=mx(0,mx(al.y-bh.y,bl.y-ah.y));
 double z=mx(0,mx(al.z-bh.z,bl.z-ah.z));
 return x*x+y*y+z*z;
}
static void xbox(const X*x,const Node*n,V*lo,V*hi){
 V c=mul(add(n->lo,n->hi),.5),e=mul(sub(n->hi,n->lo),.5);
 V cc=xp(x,c);
 V ee={fabs(x->m[0])*e.x+fabs(x->m[1])*e.y+fabs(x->m[2])*e.z,
       fabs(x->m[3])*e.x+fabs(x->m[4])*e.y+fabs(x->m[5])*e.z,
       fabs(x->m[6])*e.x+fabs(x->m[7])*e.y+fabs(x->m[8])*e.z};
 *lo=sub(cc,ee);*hi=add(cc,ee);
}
static V pt(V p,const V*t){
 V a=t[0],b=t[1],c=t[2],ab=sub(b,a),ac=sub(c,a),ap=sub(p,a);
 double d1=dot(ab,ap),d2=dot(ac,ap);
 if(d1<=0&&d2<=0)return a;
 V bp=sub(p,b);double d3=dot(ab,bp),d4=dot(ac,bp);
 if(d3>=0&&d4<=d3)return b;
 double vc=d1*d4-d3*d2;
 if(vc<=0&&d1>=0&&d3<=0)return add(a,mul(ab,d1/(d1-d3)));
 V cp=sub(p,c);double d5=dot(ab,cp),d6=dot(ac,cp);
 if(d6>=0&&d5<=d6)return c;
 double vb=d5*d2-d1*d6;
 if(vb<=0&&d2>=0&&d6<=0)return add(a,mul(ac,d2/(d2-d6)));
 double va=d3*d6-d5*d4;
 if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0)return add(b,mul(sub(c,b),(d4-d3)/((d4-d3)+(d5-d6))));
 double den=va+vb+vc;
 if(fabs(den)<1e-30)return a;
 return add(a,add(mul(ab,vb/den),mul(ac,vc/den)));
}
static double seg(V p1,V q1,V p2,V q2,V*c1,V*c2){
 V d1=sub(q1,p1),d2=sub(q2,p2),r=sub(p1,p2);
 double a=dot(d1,d1),e=dot(d2,d2),f=dot(d2,r),s=0,t=0;
 if(a<=1e-24&&e<=1e-24){s=t=0;}
 else if(a<=1e-24){t=cl(f/e,0,1);}
 else{
  double c=dot(d1,r);
  if(e<=1e-24)s=cl(-c/a,0,1);
  else{
   double b=dot(d1,d2),den=a*e-b*b;
   if(den>1e-30)s=cl((b*f-c*e)/den,0,1);
   t=(b*s+f)/e;
   if(t<0){t=0;s=cl(-c/a,0,1);}
   else if(t>1){t=1;s=cl((b-c)/a,0,1);}
  }
 }
 *c1=add(p1,mul(d1,s));*c2=add(p2,mul(d2,t));
 V d=sub(*c1,*c2);return dot(d,d);
}
static int separated(V axis,const V*a,const V*b){
 double l=dot(axis,axis);if(l<1e-24)return 0;
 double inv=1/sqrt(l),a0=1e9,a1=-1e9,b0=1e9,b1=-1e9;
 for(int i=0;i<3;i++){
  double pa=dot(axis,sub(a[i],a[0]))*inv,pb=dot(axis,sub(b[i],a[0]))*inv;
  a0=mn(a0,pa);a1=mx(a1,pa);b0=mn(b0,pb);b1=mx(b1,pb);
 }
 return a1<b0-1e-9||b1<a0-1e-9;
}
static int intersect(const V*a,const V*b){
 for(int k=0;k<3;k++){
  double al=mn(ax(a[0],k),mn(ax(a[1],k),ax(a[2],k))),ah=mx(ax(a[0],k),mx(ax(a[1],k),ax(a[2],k)));
  double bl=mn(ax(b[0],k),mn(ax(b[1],k),ax(b[2],k))),bh=mx(ax(b[0],k),mx(ax(b[1],k),ax(b[2],k)));
  if(ah<bl-1e-9||bh<al-1e-9)return 0;
 }
 V ea[3],eb[3];
 for(int i=0;i<3;i++){ea[i]=sub(a[(i+1)%3],a[i]);eb[i]=sub(b[(i+1)%3],b[i]);}
 V na=cross(ea[0],ea[1]),nb=cross(eb[0],eb[1]);
 if(separated(na,a,b)||separated(nb,a,b))return 0;
 for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(separated(cross(ea[i],eb[j]),a,b))return 0;
 for(int i=0;i<3;i++){
  if(separated(cross(na,ea[i]),a,b))return 0;
  if(separated(cross(nb,eb[i]),a,b))return 0;
 }
 return 1;
}
static V midpoint_near(const V*a,const V*b,double*bestout){
 double best=1e9;V where=b[0];
 for(int i=0;i<3;i++){
  V q=pt(a[i],b),d=sub(a[i],q);double v=dot(d,d);
  if(v<best){best=v;where=q;}
  q=pt(b[i],a);d=sub(b[i],q);v=dot(d,d);
  if(v<best){best=v;where=b[i];}
 }
 for(int i=0;i<3;i++)for(int j=0;j<3;j++){
  V c1,c2;double v=seg(a[i],a[(i+1)%3],b[j],b[(j+1)%3],&c1,&c2);
  if(v<best){best=v;where=c2;}
 }
 *bestout=best;return where;
}
static int edgehit(const V*a,const V*b,V*out){
 for(int i=0;i<3;i++){
  V o=a[i],d=sub(a[(i+1)%3],o),e1=sub(b[1],b[0]),e2=sub(b[2],b[0]);
  V p=cross(d,e2);double det=dot(e1,p);if(fabs(det)<1e-15)continue;
  V s=sub(o,b[0]);double u=dot(s,p)/det;if(u< -1e-8||u>1+1e-8)continue;
  V q=cross(s,e1);double v=dot(d,q)/det;if(v< -1e-8||u+v>1+1e-8)continue;
  double t=dot(e2,q)/det;
  if(t>=-1e-8&&t<=1+1e-8){*out=add(o,mul(d,t));return 1;}
 }
 return 0;
}

// X maps B into A's local coordinates.
// out: intersection pairs, B triangle index, nearest distance,
//      contact point in B, nearest point in B, nearest A triangle, nearest B triangle
typedef struct {
 Tree *A,*B; X x; int *hist,*countOnly;
 double pairs,limit2; V contact,nearpt;int ci,ni,nj;
 int first;
} Ctx;
static void contact_walk(Ctx*c,int ia,int ib){
 Node*a=&c->A->nodes[ia],*b=&c->B->nodes[ib];V lo,hi;
 xbox(&c->x,b,&lo,&hi);
 if(boxdist2(a->lo,a->hi,lo,hi)>1e-16)return;
 if(!a->count||!b->count){
  if(a->count){contact_walk(c,ia,b->left);contact_walk(c,ia,b->right);}
  else if(b->count){contact_walk(c,a->left,ib);contact_walk(c,a->right,ib);}
  else{
   V ea=sub(a->hi,a->lo),eb=sub(hi,lo);
   if(dot(ea,ea)>dot(eb,eb)){contact_walk(c,a->left,ib);contact_walk(c,a->right,ib);}
   else{contact_walk(c,ia,b->left);contact_walk(c,ia,b->right);}
  }
  return;
 }
 for(int j=b->start;j<b->start+b->count;j++){
  int bi=c->B->order[j];V bt[3];
  for(int k=0;k<3;k++)bt[k]=xp(&c->x,c->B->t[bi][k]);
  for(int i=a->start;i<a->start+a->count;i++){
   int ai=c->A->order[i];V*at=c->A->t[ai];
   if(intersect(at,bt)){
    c->pairs++;c->hist[bi]++;
    if(c->ci<0){
     V p;
     if(!edgehit(at,bt,&p)&&!edgehit(bt,at,&p)){double d;p=midpoint_near(at,bt,&d);}
     // inverse rigid transform
     V q=sub(p,c->x.t);double*m=c->x.m;
     c->contact=(V){m[0]*q.x+m[3]*q.y+m[6]*q.z,m[1]*q.x+m[4]*q.y+m[7]*q.z,m[2]*q.x+m[5]*q.y+m[8]*q.z};
     c->ci=bi;
    }
   }
  }
 }
}
static void dist_walk(Ctx*c,int ia,int ib){
 Node*a=&c->A->nodes[ia],*b=&c->B->nodes[ib];V lo,hi;
 xbox(&c->x,b,&lo,&hi);
 if(boxdist2(a->lo,a->hi,lo,hi)>=c->limit2)return;
 if(a->count&&b->count){
  for(int j=b->start;j<b->start+b->count;j++){
   int bi=c->B->order[j];V bt[3];
   for(int k=0;k<3;k++)bt[k]=xp(&c->x,c->B->t[bi][k]);
   for(int i=a->start;i<a->start+a->count;i++){
    int ai=c->A->order[i];double d;
    V p=midpoint_near(c->A->t[ai],bt,&d);
    if(d<c->limit2){
     c->limit2=d;c->ni=ai;c->nj=bi;
     V q=sub(p,c->x.t);double*m=c->x.m;
     c->nearpt=(V){m[0]*q.x+m[3]*q.y+m[6]*q.z,m[1]*q.x+m[4]*q.y+m[7]*q.z,m[2]*q.x+m[5]*q.y+m[8]*q.z};
    }
   }
  }
  return;
 }
 int l1,r1,l2,r2;
 V ea=sub(a->hi,a->lo),eb=sub(hi,lo);
 if(!a->count&&(b->count||dot(ea,ea)>dot(eb,eb))){l1=a->left;r1=a->right;l2=ib;r2=ib;}
 else{l1=ia;r1=ia;l2=b->left;r2=b->right;}
 V llo,lhi,rlo,rhi;
 xbox(&c->x,&c->B->nodes[l2],&llo,&lhi);xbox(&c->x,&c->B->nodes[r2],&rlo,&rhi);
 double dl=boxdist2(c->A->nodes[l1].lo,c->A->nodes[l1].hi,llo,lhi);
 double dr=boxdist2(c->A->nodes[r1].lo,c->A->nodes[r1].hi,rlo,rhi);
 if(dl<=dr){dist_walk(c,l1,l2);dist_walk(c,r1,r2);}
 else{dist_walk(c,r1,r2);dist_walk(c,l1,l2);}
}
void tree_test(void*A,void*B,const double*matrix,int*hist,double*out,int distance){
 Ctx c={0};c.A=A;c.B=B;c.hist=hist;c.ci=-1;c.ni=-1;c.nj=-1;c.limit2=.30*.30;
 memcpy(c.x.m,matrix,9*sizeof(double));c.x.t=(V){matrix[9],matrix[10],matrix[11]};
 if(c.A->n&&c.B->n){
  contact_walk(&c,0,0);
  if(!c.pairs&&distance)dist_walk(&c,0,0);
 }
 out[0]=c.pairs;out[1]=c.ci;
 out[2]=c.pairs?0:distance?sqrt(c.limit2):1e9;
 out[3]=c.contact.x;out[4]=c.contact.y;out[5]=c.contact.z;
 out[6]=c.nearpt.x;out[7]=c.nearpt.y;out[8]=c.nearpt.z;
 out[9]=c.ni;out[10]=c.nj;
}

// Solid cylindrical tire envelope, including surfaces wholly inside the tire.
// Input triangles are already in the cylinder's local frame.
static int clip(V*in,int n,V*out,double bound,double sign){
 int m=0;if(!n)return 0;
 for(int i=0;i<n;i++){
  V a=in[i],b=in[(i+1)%n];
  int ia=sign*(a.x-bound)>=0,ib=sign*(b.x-bound)>=0;
  if(ia)out[m++]=a;
  if(ia!=ib){double t=(bound-a.x)/(b.x-a.x);out[m++]=add(a,mul(sub(b,a),t));}
 }
 return m;
}
int cylinder_hits(const double*p,int n,double hw,double R,int*hits){
 int count=0;
 for(int i=0;i<n;i++){
  hits[i]=0;const double*z=p+9*i;
  double lo=mn(z[0],mn(z[3],z[6])),hi=mx(z[0],mx(z[3],z[6]));
  if(hi< -hw||lo>hw)continue;
  double yl=mn(z[1],mn(z[4],z[7])),yh=mx(z[1],mx(z[4],z[7]));
  double zl=mn(z[2],mn(z[5],z[8])),zh=mx(z[2],mx(z[5],z[8]));
  double yy=mx(0,mx(yl,-yh)),zz=mx(0,mx(zl,-zh));
  if(yy*yy+zz*zz>R*R)continue;
  V a[3],b[8],q[10];
  for(int k=0;k<3;k++)a[k]=(V){z[k*3],z[k*3+1],z[k*3+2]};
  int m=clip(a,3,b,-hw,1);m=clip(b,m,q,hw,-1);if(!m)continue;
  double best=1e9;int pos=0,neg=0,has=0;
  for(int k=0;k<m;k++){
   V u=q[k],v=q[(k+1)%m];double dy=v.y-u.y,dz=v.z-u.z,ll=dy*dy+dz*dz;
   double t=ll>0?cl(-(u.y*dy+u.z*dz)/ll,0,1):0;
   best=mn(best,hypot(u.y+t*dy,u.z+t*dz));
   double cr=u.y*v.z-u.z*v.y;
   if(cr>1e-12)pos=1;if(cr< -1e-12)neg=1;
   if(fabs(cr)>1e-12)has=1;
  }
  if(m>=3&&has&&!(pos&&neg))best=0;
  if(best<=R){hits[i]=1;count++;}
 }
 return count;
}
