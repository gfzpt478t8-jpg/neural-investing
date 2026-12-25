#include <algorithm>
#include <cmath>
#include <vector>
// z stores cumulative standard normal shocks, year-major. Linear sample quantiles.
extern "C" void price(int n, int m, const double* z, const double* x, double* y) {
 std::vector<double> p(n);
 for (int i=0;i<m;++i,x+=3) {
  double drift=0., decay=1., disc=1.;
  std::fill(p.begin(),p.end(),0.);
  for(int t=0;t<5;++t) {
   drift+=.03+(x[0]-.03)*decay;
   decay*=.65;
   disc/=(1+x[2]);
   double a=.16*disc*std::exp(drift);
   if(t==4) a*=1.+1.025/(x[2]-.025);
   for(int j=0;j<n;++j) p[j]+=a*std::exp(x[1]*z[t*n+j]);
  }
  auto b=p.begin();
  for(double q:{.05,.50,.95}){
   double u=(n-1)*q; int k=int(u);
   auto h=p.begin()+k;
   std::nth_element(b,h,p.end());
   *y++=*h+(u-k)*(*std::min_element(h+1,p.end())-*h);
   b=h+1;
  }
 }
}
