// Two geocentric rotations applied to the same aberrated ray.
// ERFA 2.0.1. Unit vectors use ICRS axes. Inputs are already light-time corrected.
#include <math.h>
#include <stdio.h>
#include "erfa.h"
#include "erfam.h"

static void pair(double a, double b) {
    printf(" %.17g %.17g", a, b);
}

static void vector(double v[3]) {
    printf(" %.17g %.17g %.17g", v[0], v[1], v[2]);
}

static void matrix(double a[3][3]) {
    for (int i=0; i<3; ++i) vector(a[i]);
}

static void rotation(double bpn[3][3], double v[3]) {
    double a,d,r[3];
    eraRxp(bpn, v, r);
    eraC2s(r, &a, &d);
    pair(eraAnp(a), d);
}

int main(void) {
    int dt;
    double a,d,r;
    while (scanf("%d%lf%lf%lf",&dt,&a,&d,&r)==4) {
        if (dt < -1 || dt > 1 || !isfinite(a) || !isfinite(d) || !isfinite(r) ||
            a<=0 || a>=ERFA_D2PI || fabs(d)>=ERFA_DPI/2 || r<0) return 2;
        double t0,utz,b0,tai,f,tt;
        if (eraDtf2d("UTC",2026,12,30,15,57,13+dt,&t0,&utz)!=0 ||
            eraUtctai(t0,utz,&b0,&tai)!=0 || eraTaitt(b0,tai,&f,&tt)!=0 ||
            fabs(((f-t0)+(tt-utz))*ERFA_DAYSEC-69.184)>1e-6) return 3;
        eraASTROM geo;
        double eo, modern[3][3], historical[3][3];
        eraApci13(f,tt,&geo,&eo);
        eraPnm06a(f,tt,modern);
        eraPnm80(f,tt,historical);
        double p[3],q[3],h[3],norm,natural[3],proper[3];
        eraS2c(a,d,p);
        if (r>0) {
            // Approximate the solar position at deflection by the solar
            // position at reception. Use the supplied retarded ray and range.
            for (int i=0;i<3;++i) h[i]=geo.em*geo.eh[i]+r*p[i];
            eraPn(h,&norm,q);
            if (norm<0.1) return 4;
            eraLd(1,p,q,geo.eh,geo.em,1e-6,natural);
        } else {
            eraLdsun(p,geo.eh,geo.em,natural);
        }
        eraAb(natural,geo.v,geo.em,geo.bm1,proper);
        double ri,di,origin;
        eraAtci13(a,d,0,0,0,0,f,tt,&ri,&di,&origin);
        if (fabs(eo-origin)>1e-13) return 5;
        printf("%d",dt);
        pair(f,tt);
        pair(geo.em,geo.bm1);
        vector(geo.eh);
        vector(geo.v);
        matrix(modern);
        matrix(historical);
        rotation(modern,proper);
        rotation(historical,proper);
        pair(eraAnp(ri-origin),di);
        printf("\n");
    }
    return feof(stdin) ? 0 : 6;
}
