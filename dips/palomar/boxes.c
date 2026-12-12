/* Independent box maximizer for checking the published masks. No timing truth is
 * passed to scan(). The outer loop constructs disclosures for a retrospective
 * check, and never contributes new blinded results. */
#include <math.h>
#include <stddef.h>
#include <stdlib.h>

static int cmp(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

static double middle(double *a, int n) {
    qsort(a, (size_t)n, sizeof *a, cmp);
    return 0.5 * (a[(n-1)/2] + a[n/2]);
}

static double scan(int n, const double *t, const double *y, double *work) {
    const double widths[] = {.08, .15, .23, .30, .60, 1.2, 1.8, 2.2, 2.6};
    for (int j = 0; j < n; ++j) work[j] = y[j];
    double med = middle(work, n);
    for (int j = 0; j < n; ++j) work[j] = fabs(y[j]-med);
    double mad = fmax(1.0e-5, 1.4826 * middle(work, n));
    double dt = (t[n-1] - t[0]) / (n-1);
    work[0] = 0;
    for (int j = 0; j < n; ++j) work[j+1] = work[j] + (med-y[j]);
    double best = 6.0, center = -1.0;
    for (size_t i = 0; i < sizeof widths / sizeof widths[0]; ++i) {
        int size = (int)nearbyint(widths[i]/dt);
        if (size < 2) size = 2;
        if (size > n) continue;
        /* Maximize the sum within a width before comparing across widths. */
        int winner = -1;
        double largest = .18 * size;
        for (int stop = size; stop <= n; ++stop) {
            double sum = work[stop] - work[stop-size];
            if (sum > largest) { largest = sum; winner = stop; }
        }
        double z = largest / sqrt((double)size) / mad;
        if (winner >= 0 && z > best) {
            best = z;
            center = 0.5 * (t[winner-size] + t[winner-1]);
        }
    }
    return center;
}

static double primitive(double t, const double *tab) {
    double u = 4000.0 * fabs(t);
    if (u >= 8000.0) return copysign(1.0,t) * tab[8000];
    int j = (int)u;
    double f = u - j;
    return copysign(1.0,t) * ((1.0-f)*tab[j] + f*tab[j+1]);
}

/* Compare a native exposure and two coarsenings without re-reading Python
 * schedules. A negative time indicates the full unmodified block. */
double replay(int n, int g, const double *native, const double *flux,
              double amplitude, double center, const double *table) {
    if ((g!=1 && g!=5 && g!=20) || n < 2*g || n%g) return NAN;
    double *a = malloc(sizeof(double)*(size_t)(3*(n/g)+1));
    if (!a) return NAN;
    double *t=a, *y=t+n/g, *work=y+n/g;
    for (int k = 0; k < n/g; ++k) {
        double sum=0.0, time=0.0;
        for (int i = k*g; i < (k+1)*g; ++i) {
            double d = native[i] - center;
            double v = flux[i];
            if (center >= 0 && fabs(d)<=2.1) {
                v -= amplitude * (primitive(d+.0025,table)-primitive(d-.0025,table)) / .005;
            }
            time += native[i];
            sum += v;
        }
        t[k] = time/g;
        y[k] = sum/g;
    }
    double answer=scan(n/g,t,y,work);
    free(a);
    return answer;
}
