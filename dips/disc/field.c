/* Scalar Fresnel field outside an opaque circular disk. Distances in km.
   No FFT, external tables, astronomical libraries, data files or I/O paths.
   C99, cc -std=c99 -O3 field.c -lm -o field. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static const double pi = 3.14159265358979323846264338328;
static const double radius = 2.15;
static const double dz = 2.2023 * 149597870.7;
static const double star_radius = .05;
static const double speed = 14.5;
static const double wavelengths[] = {550e-12, 700e-12};
static const double impact[] = {0, 1, 1.935};

/* The disk complement is 1 plus the angular average of
   R(R-r cos(t)) (exp(i pi q / lambda z) - 1)/q, q=R^2+r^2-2Rr cos(t).
   Integrate the even periodic function at shifted nodes. The removable
   singularity drops out when both the numerator and normal vanish. */
static double point(double r, double lambda, int refinement) {
    double a = pi / (lambda * dz);
    double bandwidth = 2.0 * a * radius * r;
    int n = refinement * (int)ceil(.5 * (bandwidth + 14*cbrt(1+bandwidth) + 64));
    double real = 0., imag = 0.;
    for (int j=0; j<n; ++j) {
        double c = cos(pi*(j+.5)/n);
        double q = (r-radius)*(r-radius)+2*radius*r*(1-c);
        double normal = radius * (radius - r*c);
        if (q > 0) {
            double z = normal/q;
            real += z * (cos(a*q) - 1);
            imag += z * sin(a*q);
        }
    }
    real = 1. + real/n;
    imag /= n;
    return real*real + imag*imag;
}

static double lookup(double *table, int n, double dr, double r) {
    double u = r/dr;
    int j = (int)floor(u);
    if (j < 0 || j+1 >= n) exit(2);
    return table[j] + (u-j)*(table[j+1]-table[j]);
}

/* Equal area in concentric annuli, uniform angle within each annulus. */
static double resolved(double *table, int n, double dr, double r, int f) {
    int nr=4*f, nt=12*f;
    double sum=0;
    for (int i=0; i<nr; ++i) {
        double s = star_radius * sqrt((i+.5)/nr);
        for (int j=0; j<nt; ++j) {
            double c = cos(2*pi*(j+.5)/nt);
            double x = sqrt((r-s)*(r-s) + 2*r*s*(1-c));
            sum += lookup(table,n,dr,x);
        }
    }
    return sum/(nr*nt);
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    int f = atoi(argv[1]);
    if (f != 1 && f != 2) return 2;
    double dr = .004/f, dt = .0005/f;
    int n = 7300*f + 1;
    double *table = calloc(n, sizeof(double));
    if (!table) return 3;
    double probes[] = {0, .02, 1., 2.15, 2.7, 5.};
    for (int w=0; w<2; ++w)
        for (int p=0; p<6; ++p)
            printf("P %d %d %.16g\n",w,p,point(probes[p],wavelengths[w],f));
    for (int j=0; j<n; ++j) {
        for (int w=0; w<2; ++w) table[j] += .5*point(j*dr,wavelengths[w],f);
        if (!isfinite(table[j]) || table[j] < 0) return 4;
    }
    for (int b=0; b<3; ++b) {
        double previous=0., total=0.;
        for (int i=0; i<=4000*f; ++i) {
            double r = hypot(i*dt*speed, impact[b]);
            double deficit = 1. - resolved(table,n,dr,r,f);
            if (!isfinite(deficit)) return 5;
            if (i) total += .5 * dt * (previous + deficit);
            printf("C %d %d %.17g\n", b, i, total);
            previous=deficit;
        }
    }
    free(table);
    return 0;
}
