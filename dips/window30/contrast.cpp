// Independent binary pipe. Input is a cadence and fixed-length flux traces.
// Each reply is the complete list of tags in microseconds. No trial metadata.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    if (argc != 2) return 2;
    const std::string arg(argv[1]);
    const int dt = arg=="10000" ? 10000 : arg=="25000" ? 25000 : 0;
    if (!dt) return 2;
    const int n=330000000/dt;
    const int pad=(2750000+dt-1)/dt;
    const int inner=(2300000+dt-1)/dt, outer=2750000/dt;
    const int core=25000/dt;
    const std::uint16_t one=1;
    if (*reinterpret_cast<const unsigned char*>(&one) != 1) return 2;
    std::vector<std::int64_t> signal(n), sums(n+1,0);
    for (;;) {
        const auto size=static_cast<std::streamsize>(n*sizeof(std::int64_t));
        if (!std::cin.read(reinterpret_cast<char*>(signal.data()),size))
            return std::cin.eof() && std::cin.gcount()==0 ? 0 : 3;
        // 33,000 samples and at most 46 values in a flank. This bound
        // keeps all prefix sums and both products inside signed 64 bits.
        for (int i=0; i<n; ++i) {
            if (signal[i]<-200000000000LL || signal[i]>200000000000LL) return 4;
            sums[i+1]=sums[i]+signal[i];
        }
        bool first=true;
        for (int i=pad; i<n-pad; ++i) {
            const auto a=sums[i-inner+1]-sums[i-outer];
            const auto b=sums[i+outer+1]-sums[i+inner];
            const auto c=sums[i+core+1]-sums[i-core];
            if (std::min(a,b)>0 && 100*c*(outer-inner+1)<=82*std::min(a,b)*(2*core+1)) {
                if (!first) std::cout << ' ';
                std::cout << dt/2+i*dt;
                first=false;
            }
        }
        std::cout << '\n' << std::flush;
        if (!std::cout) return 5;
    }
}
