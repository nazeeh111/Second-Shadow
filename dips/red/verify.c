/* Independent checker for the recorded masks. scan() never receives the truth. */
#include "../palomar/boxes.c"
double red(const double *flux, const double *optical, double center, double light) {
    const int n=24101;
    double *buffer=malloc(sizeof(double)*(size_t)(3*n+1));
    if (!buffer) return NAN;
    double *t=buffer, *y=t+n, *aux=y+n;
    for(int j=0;j<n;j++) {
        t[j]=j/100.0;
        y[j]=flux[j];
        double u=t[j]-center;
        if(center>=0 && fabs(u)<=2.1) {
            double area=primitive(u+.005,optical)-primitive(u-.005,optical);
            y[j]-=(1.0-pow(10.,-.52))*light*area/.010;
        }
    }
    double answer=scan(n,t,y,aux);
    free(buffer);
    return answer;
}
