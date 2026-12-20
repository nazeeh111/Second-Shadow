// Input contains an array length, optional constant step (microseconds),
// irregular time labels if needed, then signed samples in common fixed units.
// Return every local trigger in a bit mask. No injections or metadata enter.
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace {
using Time=std::int64_t;
using Sum=__int128;

void must(bool ok) {
    if (!ok) std::exit(2);
}

template <typename T> void get(std::vector<T> &v) {
    must(std::fread(v.data(),sizeof(T),v.size(),stdin)==v.size());
}

struct Span {
    const Time low, high;
    std::size_t first=0,end=0;
    void advance(Time now,const std::vector<Time> &t) {
        while (first<t.size() && t[first]<now+low) ++first;
        if (end<first) end=first;
        while (end<t.size() && t[end]<=now+high) ++end;
    }
    std::size_t size() const {return end-first;}
    Sum total(const std::vector<Sum> &p) const {return p[end]-p[first];}
};

void observe(std::uint32_t n,std::uint32_t step) {
    must(n>=3 && n<=2000000 && step<=25000);
    std::vector<Time> t(n),y(n);
    if (!step) get(t);
    else for (std::size_t i=0;i<n;++i) t[i]=Time(step)*Time(i);
    get(y);
    std::vector<Sum> p(n+1);
    must(t.front()==0);
    for (std::size_t i=0;i<n;++i) {
        if (i) must(t[i]>t[i-1] && t[i]<=t[i-1]+25000);
        p[i+1]=p[i]+y[i];
    }
    must(t.back()>=241000000);
    // N<=2e6, |sample|<=2^63. All cross products have magnitude
    // <=100*(2e6)^2*2^63 < 2^112, including the threshold comparisons.
    std::vector<std::uint8_t> hits((n+7)/8);
    Span left{-2750000,-2300000}, middle{-25000,25000}, right{2300000,2750000};
    for (std::size_t i=0;i<n;++i) {
        if (t[i]<2750000 || t[i]+2750000>t.back()) continue;
        for (auto f : {&left,&middle,&right}) f->advance(t[i],t);
        if (middle.size()<3 || !left.size() || !right.size()) continue;
        if (left.total(p)<=0 || right.total(p)<=0) continue;
        // Require the fraction against both sides separately.
        const Sum value=100*middle.total(p);
        if (value*left.size() <= 82*left.total(p)*middle.size() &&
            value*right.size() <= 82*right.total(p)*middle.size())
            hits[i/8]|=std::uint8_t(1u<<(i%8));
    }
    must(std::fwrite(hits.data(),1,hits.size(),stdout)==hits.size());
    must(std::fflush(stdout)==0);
}
}

int main() {
    while (true) {
        std::array<std::uint32_t,2> header{};
        const auto n=std::fread(header.data(),1,sizeof(header),stdin);
        if (!n && std::feof(stdin)) return 0;
        must(n==sizeof(header));
        observe(header[0],header[1]);
    }
}
