/* Independent ICRF to apparent-place and terrestrial calculation, ERFA 2.0.1.
 * UT1 is approximated by UTC. No atmosphere, terrain or ephemeris fit. */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "erfa.h"
#include "erfam.h"

typedef struct {
    int day, hour, minute;
    double sec;
    int rh, rm;
    double rs;
    int dd, dm;
    double ds;
    double separation, position, speed, distance;
} Event;
static const Event input[3] = {
    {21,0,38,16.2,6,39,6.4170,21,31,3.839,1.906,1.10,-14.50,2.2023},
    {23,7,15,29.8,6,36,57.4055,21,31,33.491,1.504,1.10,-14.71,2.1970},
    {30,15,57,13.0,6,29,50.6175,21,33,0.019,0.152,1.08,-14.95,2.1905}
};

typedef struct {
    double ut1,ut2,tt1,tt2,ra,dec,along[3],across[3],offset,velocity;
} Shadow;

static void valid(int rc){if(rc!=0)exit(3);}

static Shadow build(Event v){
    Shadow t;
    double utc1,utc2,tai1,tai2,ra,dec,ri,eo,n[3],e[3],north[3];
    valid(eraDtf2d("UTC",2026,12,v.day,v.hour,v.minute,v.sec,&utc1,&utc2));
    valid(eraUtcut1(utc1,utc2,0,&t.ut1,&t.ut2));
    valid(eraUtctai(utc1,utc2,&tai1,&tai2));
    valid(eraTaitt(tai1,tai2,&t.tt1,&t.tt2));
    valid(eraTf2a('+',v.rh,v.rm,v.rs,&ra));
    valid(eraAf2a('+',v.dd,v.dm,v.ds,&dec));
    /* Input star coordinates have already been propagated in ICRF. */
    eraAtci13(ra,dec,0,0,0,0,t.tt1,t.tt2,&ri,&t.dec,&eo);
    t.ra=eraAnp(ri-eo);
    eraS2c(t.ra,t.dec,n);
    eraS2c(t.ra+ERFA_DPI/2,0,e);
    eraPxp(n,e,north);
    for(int j=0;j<3;j++){
        double a=v.position*ERFA_DD2R;
        t.along[j]=cos(a)*e[j]-sin(a)*north[j];
        t.across[j]=sin(a)*e[j]+cos(a)*north[j];
    }
    t.offset=sin(v.separation*ERFA_DAS2R)*v.distance*ERFA_DAU/1000;
    t.velocity=v.speed;
    return t;
}

static double angle(Shadow *s,double dt){
    return eraGst06a(s->ut1,s->ut2+dt/ERFA_DAYSEC,s->tt1,s->tt2+dt/ERFA_DAYSEC);
}

static double residual(Shadow *s, double xyz[3],double dt,double *cross){
    double theta=angle(s,dt),p[3];
    p[0]=(xyz[0]*cos(theta)-xyz[1]*sin(theta))/1000;
    p[1]=(xyz[0]*sin(theta)+xyz[1]*cos(theta))/1000;
    p[2]=xyz[2]/1000;
    *cross=eraPdp(s->across,p)-s->offset;
    return eraPdp(s->along,p)-s->velocity*dt;
}

static void sun(Shadow *s,double dt,double *ra,double *dec){
    double b[2][3],h[2][3],dist,n[3],v[3],u[3],a[3],p[3],r[3][3];
    double tt=s->tt2+dt/ERFA_DAYSEC;
    valid(eraEpv00(s->tt1,tt,h,b));
    eraSxp(-1,h[0],u);
    eraPn(u,&dist,n);
    eraSxp(1/ERFA_DC,b[1],v);
    eraAb(n,v,dist,sqrt(1-eraPdp(v,v)),a);
    eraPnm06a(s->tt1,tt,r);
    eraRxp(r,a,p);
    eraC2s(p,ra,dec);
}

int main(void){
    Shadow all[3];
    for(int k=0;k<3;k++) all[k]=build(input[k]);
    double latitude,longitude,at;
    int k,count=0,rc;
    while((rc=scanf("%d %lf %lf %lf",&k,&latitude,&longitude,&at))==4){
        if(k<0||k>2||fabs(latitude)>90||fabs(longitude)>180)return 4;
        Shadow *s=all+k;
        double xyz[3],p=latitude*ERFA_DD2R,l=longitude*ERFA_DD2R;
        valid(eraGd2gc(ERFA_WGS84,l,p,0,xyz));
        double lo=-500,hi=500,cross;
        for(int it=0;it<38;it++){
            double t=(lo+hi)/2;
            if(residual(s,xyz,t,&cross)<0)lo=t;
            else hi=t;
        }
        double t=(lo+hi)/2;
        if(fabs(residual(s,xyz,t,&cross))>1.e-6)return 5;
        double minStar=100,maxSun=-100,maxStar=-100;
        for(int i=0;i<=25;i++){
            double dt=(at==9999?t:at)+(i==25?121:-120+10*i),theta=angle(s,dt)+l;
            double a,star,solar,ra,dec;
            eraHd2ae(theta-s->ra,s->dec,p,&a,&star);
            sun(s,dt,&ra,&dec);
            eraHd2ae(theta-ra,dec,p,&a,&solar);
            minStar=fmin(minStar,star*ERFA_DR2D);
            maxStar=fmax(maxStar,star*ERFA_DR2D);
            maxSun=fmax(maxSun,solar*ERFA_DR2D);
        }
        printf("%d %.8f %.8f %.9f %.9f %.10f %.10f %.9f\n",count++,t,cross,minStar,maxSun,s->ra,s->dec,maxStar);
    }
    return rc==EOF && count>0 ? 0:6;
}
