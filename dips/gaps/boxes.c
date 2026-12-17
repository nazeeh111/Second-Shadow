/* An isolated observer. Input is only n, step or time tags (us) and normalized
   double samples. The two searches use the same depth and noise criteria.
   Run on a local pipe to the Python driver on the same machine. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>

typedef struct {int a, b;} box; /* support [a,b), or a=b=-1 */
static int cmp(const void *p, const void *q) {
    const double x=*(const double*)p,y=*(const double*)q;
    return (x>y)-(x<y);
}
static double median(double *y, int n) {
    qsort(y,(size_t)n,sizeof(*y),cmp);
    return .5*(y[(n-1)/2]+y[n/2]);
}
static int64_t twice(const int64_t *t, box v) {
    return t[v.a]+t[v.b-1];
}
static box search(int n, const int64_t *t, const double *prefix, double sigma,
                  box omit) {
    const double widths[]={.08,.15,.23,.30,.60,1.2,1.8,2.2,2.6};
    const double dt=((double)t[n-1]/1000000.)/(n-1);
    double best=0;
    box ans={-1,-1};
    for (size_t j=0;j<sizeof(widths)/sizeof(widths[0]);++j) {
        double count=nearbyint(widths[j]/dt);
        if(count>n)continue;
        int k=count<2?2:(int)count;
        double scale=sigma*sqrt((double)k);
        double limit=fmax(.18*k,scale*fmax(6.,best));
        for(int i=0;i<=n-k;++i) {
            const double value=prefix[i+k]-prefix[i];
            if(value<=limit)continue;
            box v={i,i+k};
            if(omit.a>=0){
                if(v.b>omit.a && v.a<omit.b)continue;
                if(llabs(twice(t,omit)-twice(t,v))<600000)continue;
            }
            ans=v;
            best=value/scale;
            limit=fmax(.18*k,scale*fmax(6.,best));
        }
    }
    return ans;
}
static int read_trace(uint32_t count,uint32_t step) {
    if(count<2||count>2000000||step>2000000)return 2;
    int n=(int)count;
    int64_t *t=malloc(sizeof(*t)*count);
    double *y=malloc(sizeof(*y)*count);
    double *work=malloc(sizeof(*work)*(count+1));
    if(!t||!y||!work)return 3;
    if(step){
        for(int j=0;j<n;++j)t[j]=(int64_t)j*step;
    }else if(fread(t,sizeof(*t),count,stdin)!=count)return 4;
    if(fread(y,sizeof(*y),count,stdin)!=count)return 4;
    if(t[0]!=0)return 5;
    for(int j=0;j<n;++j){
        if((j>0&&t[j]<=t[j-1])||t[j]>INT64_C(4000000000000))return 5;
        if(!isfinite(y[j])||fabs(y[j])>1.0e12)return 5;
    }
    memcpy(work,y,sizeof(*work)*count);
    double base=median(work,n);
    for(int j=0;j<n;++j)work[j]=fabs(y[j]-base);
    double sigma=fmax(.00001,1.4826*median(work,n));
    work[0]=0;
    for(int j=0;j<n;++j)work[j+1]=work[j]+(base-y[j]);
    box empty={-1,-1};
    box first=search(n,t,work,sigma,empty);
    box second=first.a<0?empty:search(n,t,work,sigma,first);
    int witness=-1;
    if(second.a>=0){
        box early=first.a<second.a?first:second;
        box late=first.a<second.a?second:first;
        for(int k=early.b;k<late.a;++k){
            if(y[k]>=base-.10){witness=k;break;}
        }
    }
    free(t);
    free(y);
    free(work);
    if(printf("%d %d %d %d %d\n",first.a,first.b,second.a,second.b,witness)<0)return 6;
    return fflush(stdout)==0?0:6;
}
int main(void) {
    for(;;){
        uint32_t header[2];
        size_t bytes=fread(header,1,sizeof(header),stdin);
        if(bytes==0&&feof(stdin))return 0;
        if(bytes!=sizeof(header))return 4;
        int result=read_trace(header[0],header[1]);
        if(result)return result;
    }
}
