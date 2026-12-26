#include <cmath>
#include <algorithm>
using std::max;
static inline double exact(double g,double r,double w,double d){
    double p=1,z=0;
    for(int j=0;j<12;++j){
        double f=max(0.,1-j/d),h=.025+(max(g,0.)-.025)*f;
        z+=p*h*(1/w-1/(w+(r-w)*f));
        p*=(1+h)/(1+w);
    }
    return z;
}
static inline double approx(double g,double r,double w,double d,const double *a){
    g=max(g,0.);
    double x[6]={g,w,d,g*d,1/(1+g*60),log(r/w)};
    for(int k=0;k<6;k++)x[k]=(x[k]-a[k])/a[k+6];
    double y=a[108];
    for(int i=0;i<12;i++){
        double t=a[84+i];
        for(int k=0;k<6;k++)t+=x[k]*a[12+k*12+i];
        y+=tanh(t)*a[96+i];
    }
    return (y*a[109]+a[110])*(r-w)/w*d*(g+.0125)/r;
}
template<bool neural> double calc(const double *x,const double *a){
    double m=x[0],g=x[1],M=x[2],k=x[3],r=x[4],w=x[5],d=x[6],s=pow(1+g,x[7]);
    double v=0,df=1;
    for(int i=1;i<=3;i++){
        v-=max(0.,s*g)*k*df;
        s*=1+g;df/=1+w;
        double op=s*(m+(M-m)*i/3);
        v+=df*(op-.23*max(0.,op));
    }
    return v+df*s*max(0.,M)*.77*(1/w+(neural?approx(g,r,w,d,a):exact(g,r,w,d)));
}
extern "C" void batch(int n,int mode,const double *x,const double *a,double *out){
    if(mode)for(int i=0;i<n;++i)out[i]=calc<true>(x+i*8,a);
    else for(int i=0;i<n;++i)out[i]=calc<false>(x+i*8,a);
}
