// Direct time-major readback for U102 half light, two 125 ms stages.
// Independent of the sorted contrast ladder and the interval merger.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace {
using I=std::int64_t;
using Wide=__int128;
using Cell=std::array<I,2>;
using Bounds=std::array<I,4>;
constexpr int points=24101;
constexpr I multiplier=2000000000000000LL;
void need(bool ok){if(!ok)std::exit(2);}

struct Window { I center,left,right; };
struct Data {
    I median;
    std::vector<Window> sums;
    void read() {
        std::vector<I> x(points);
        need(std::fread(x.data(),sizeof(I),points,stdin)==points);
        for(I a:x)need(a>-(1LL<<36) && a<(1LL<<36));
        // Windows are exact, inclusive at every sampled boundary.
        for(int i=275;i<points-275;++i){
            Window t{};
            for(int j=-2;j<=2;++j)t.center+=x[i+j];
            for(int j=230;j<=275;++j){t.left+=x[i-j];t.right+=x[i+j];}
            sums.push_back(t);
        }
        std::sort(x.begin(),x.end());
        median=x[points/2];
        need(median>0);
    }
};

std::vector<Bounds> envelopes(int f) {
    const int n=25000*f;
    std::vector<Cell> y(n);
    need(std::fread(y.data(),sizeof(Cell),n,stdin)==std::size_t(n));
    for(const auto &v:y)need(v[0]<=v[1] && v[0]>=-(1LL<<52) && v[1]<=(1LL<<52));
    std::vector<Bounds> result(n);
    const int d=70*f;
    for(int i=d+1;i+d+1<n;++i) {
        I mn=y[i][0],mx=y[i][1],small=y[i][1],big=y[i][0];
        for(int j=i-d-1;j<=i+d+1;++j){
            mn=std::min(mn,y[j][0]); mx=std::max(mx,y[j][1]);
        }
        for(int j=i-d+1;j<=i+d-1;++j){
            small=std::min(small,y[j][1]); big=std::max(big,y[j][0]);
        }
        result[i]={mn,small,big,mx};
    }
    return result;
}

void calculate(const std::vector<Bounds> &profile,int f,int shift,int port,
               const Data &data,std::vector<unsigned char> &mask) {
    // Include a knot flag and a separate interior flag. Between successive
    // grid knots an entire open interval receives exactly one decision.
    for(int bin=0;bin<800*f;++bin) {
        const int phase=bin+(shift*1000-400)*f;
        const int middle=12000*f+phase;
        Window dose[4]{};
        for(int k=0;k<4;++k) {
            for(int i=-2;i<=2;++i)dose[k].center+=profile[middle+i*40*f][k];
            for(int i=230;i<=275;++i){
                dose[k].left+=profile[middle-i*40*f][3-k];
                dose[k].right+=profile[middle+i*40*f][3-k];
            }
        }
        const int limit=int(mask.size());
        const int first=275;
        const int last=points-275;
        // Images of [phase,phase+1] are reversed in time. Clip before
        // addressing arrays, retaining a singleton at either endpoint.
        for(int i=first;i<last;++i) {
            const int lower=2*((i*40-12000)*f-phase-1);
            if(lower+2<0 || lower>=limit)continue;
            auto &w=data.sums[i-first];
            unsigned char tag=0;
            for(int k=0;k<4;++k) {
                const auto &v=dose[k];
                const auto m=Wide(data.median);
                const Wide a=Wide(w.left)*multiplier-m*v.left;
                const Wide b=Wide(w.right)*multiplier-m*v.right;
                const Wide c=Wide(w.center)*multiplier-m*v.center;
                // The sums have at most 46 terms. The input bounds make
                // all scaled products smaller than 2^111 in magnitude.
                if(a>0 && b>0 && 50*46*c<=41*5*std::min(a,b))
                    tag|=1u<<(4*port+k);
            }
            for(int j=std::max(0,lower);j<=std::min(limit-1,lower+2);++j)
                mask[j]|=tag;
        }
    }
}
}

int main(int argc,char **argv) {
    need(argc==2);
    const int f=std::atoi(argv[1]);
    need(f==1 || f==10);
    Data data[3];
    for(auto &d:data)d.read();
    const auto t=envelopes(f);
    const auto u=envelopes(f);
    need(std::getc(stdin)==EOF && !std::ferror(stdin));
    for(const auto &d:data)for(int adjust:{0,1}) {
        std::vector<unsigned char> mask(2*940000*f+1);
        calculate(t,f,adjust,0,d,mask);
        calculate(u,f,adjust,1,d,mask);
        need(std::fwrite(mask.data(),1,mask.size(),stdout)==mask.size());
    }
}
