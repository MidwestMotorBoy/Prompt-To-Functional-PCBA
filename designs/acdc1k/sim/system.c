/* system.c: time-stepped model of the whole acdc1k converter with its control loops (20 ns step).
   PFC: UCC28180 per its data sheet equations 78-111 (M1, M2, current-averaging pole, gmv, EDR, OVP), CCM/DCM boost, line rectified sine.
   Isolated stage: peak-current phase-shifted bridge every half cycle of fs, leakage commutation, choke in CCM/DCM. No switching edges (psfb_wave.py has those).
   Control: CV and CC amplifiers, lowest wins, capacitor fed back from the common node, AMC1311B delay, MCU 1000 W limit at 20 kHz.
   gcc -O2 -o /tmp/system system.c -lm ;  /tmp/system SCENARIO OUT.csv [key=value ...] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define KV(X) X(vac,120) X(cbus,1360e-6) X(resr_bus,0.05) X(rs,0.015) X(cicomp,2.7e-9) X(rvc,22e3) X(cvc,4.7e-6) X(cvcp,330e-9) \
 X(llk,4.34e-6) X(lm,0.67e-3) X(fs,150e3) X(n,1.25) X(rcs,0.1) X(slope,0.15e6) X(gea,1.2) X(co,200e-6) X(esr,0.25) X(cf,4.7e-6) \
 X(rv,10e3) X(cv,1.5e-9) X(rzv,330e3) X(cpv,22e-12) X(rc,10e3) X(cc,2.2e-9) X(rzc,2.2e3) X(tfv,3e-6) X(tfc,2e-6) X(tdly,2.5e-6) \
 X(vset,400) X(iset,10) X(pset,1000) X(vslew,2000) X(r1,160) X(r2,160) X(tstep,0.7) X(tend,0.8) X(tback,9) X(t0,0.68) X(dec,50) X(tmin,200e-9) X(rbleed,100e3) X(mcu,1) X(vhi,185) X(vlo,165) X(rgtick,50e-6) X(ven,0.35) X(rstart,1e9)
#define D(a,b) static double a=b;
KV(D)
static void set(char*s){char*e=strchr(s,'=');if(!e)return;*e=0;double v=atof(e+1);
#define S(a,b) if(!strcmp(s,#a)){a=v;return;}
KV(S) fprintf(stderr,"unknown %s\n",s);exit(1);}
static double Lpfc(double i){return 355e-6/(1+.43*pow(fabs(i)/23,1.8));}   /* Wuerth 760801403, both chokes */
#define Lout Lpfc
#define LT 4096
static double tp[LT],to[LT];
int main(int c,char**v){
 for(int k=2;k<c;k++)set(v[k]);
 for(int k=0;k<LT;k++){tp[k]=Lpfc(k*40./LT);to[k]=Lout(k*40./LT);}
 const double dt=20e-9,Tp=1/65e3,Th=.5/fs,pi=M_PI; FILE*f=fopen(v[1],"w");
 fprintf(f,"t,vline,iline,vbus,vcomp,il,vo,io,ip_pk,demand,vcv,vcc,iset,duty\n");
 double il=0,vb=390,vcC=2.6,vcP=2.6,ico=0,vfb=5,phP=0; int onP=0; double toff=0;
 double iL=0,vC=0,vo=0,phH=0,ton=0,tcom=0,ip=0,ippk=0; int act=0,skip=0; double duty=0,ippkS=0,dutyS=0;
 double xv=0,cvp=0,xc=0,sv=0,si=0,dem=0,vset_now=0,iset_now=0,vadc=0,dl[256]={0}; int di=0,nd=(int)(tdly/dt); double r=r1,tm=0,vcv=0,vccx=0;
 double eIn=0,eOut=0,iq=0,vq=0,vomax=0,vomin=1e9,ilmax=0,ipmax=0,vbmin=1e9,vbmax=0,imaxl=0,ic2=0,icn=0,ico2=0; double ilrms=0;
 long N=(long)(tend/dt); int ser=0; double ntot=n,trg=0; long nsw=0;

 for(long k=0;k<N;k++){ double t=k*dt;
  /* line and PFC */
  double vl=vac*sqrt(2)*sin(2*pi*60*t),vr=fabs(vl)-1.8; if(vr<0)vr=0;
  double VC=vcP,M1=VC<1?.068:VC<2?.156*VC-.088:VC<4.5?.313*VC-.401:1.007,M2=VC<.5?0:VC<4.6?.1223*(VC-.5)*(VC-.5):2.056;
  ico+=dt*(.95e-3*M1/(7*cicomp))*(il*rs*2.5*7/M1-ico);          /* averaged current signal, pole gmi M1/(2 pi K1 C) */
  phP+=dt; if(phP>=Tp){phP-=Tp;onP=0;}
  if(!onP&&M2*1e6*phP>ico&&phP>.03*Tp&&vfb<5.45)onP=1;
  if(il*rs>.40)onP=0; if(M2<=0)onP=0;
  double lp=tp[(int)(fmin(il,39.9)*LT/40)],dl_=(onP?vr:vr-vb-1.4)-il*.12; il+=dt*dl_/lp; if(il<0)il=0; if(vr>vb)il+=0;
  double id=onP?0:il;
  vfb+=dt/10e-6*(vb*13./1013-vfb);
  double e=5-vfb,g=(fabs(e)>.25)?280e-6:56e-6,ig=g*e; if(ig>200e-6)ig=200e-6; if(ig<-200e-6)ig=-200e-6; if(fabs(e)<=.25&&ig>40e-6)ig=40e-6; if(vfb>5.35)ig-=vcP/4e3;
  double irc=(vcP-vcC)/rvc; vcC+=dt*irc/cvc; vcP+=dt*(ig-irc)/cvcp; if(vcP<0)vcP=0; if(vcP>5)vcP=5;
  /* set-points */
  if(t>=ven){double st=vslew*dt; if(vset_now<vset)vset_now=fmin(vset,vset_now+st);else vset_now=fmax(vset,vset_now-st);}
  vadc+=dt/20e-6*(vo-vadc);
  tm+=dt; if(tm>=50e-6){tm-=50e-6; iset_now=iset; if(mcu&&vadc>1&&pset/vadc<iset_now)iset_now=pset/vadc; if(t<ven)iset_now=0;}
  if(t>=tstep&&t<tback)r=r2; else r=t<ven?rstart>1e8?r1:rstart:r1;
  /* error amplifiers: x = capacitor voltage between common node and inverting input */
  sv+=dt/tfv*(vo/200-sv); si+=dt/tfc*(iL*.2-si);
  double rv_=vset_now/200,rc_=iset_now*.2;
  double iv=(sv-rv_)/rv; /* control-side assumption */
  vcv=rv_-xv-cvp; vccx=rc_-xc-(si-rc_)/rc*rzc;
  double d2=fmin(2.0,fmin(vcv,vccx)); if(d2<0)d2=0; if(t<ven)d2=0;
  dem+=dt/.3e-6*(d2-dem);
  {/* CV network: series Rz-C with Cp across; inverting node floats when the loop is not in control */
   double vinv=(vcv<=d2+1e-9||d2<=0)?rv_:dem+xv+cvp; if(d2<=0&&vcv<0)vinv=dem+xv+cvp; iv=(sv-vinv)/rv;
   double izr=cvp/rzv; xv+=dt*izr/cv; cvp+=dt*(iv-izr)/cpv; }
  {double w=(vccx<=d2+1e-9&&d2>0); double ic; if(w)ic=(si-rc_)/rc; else ic=(si-(dem+xc))/(rc+rzc); xc+=dt*ic/cc;}
  dl[di]=dem; di=(di+1)%nd; double demp=dl[di];
  double vcs=fmin(2.0,gea*demp);
  /* range switch: half windings in parallel below about 175 V, in series above; the choke current carries on, the primary follows it */
  trg+=dt; if(trg>=rgtick){trg=0; int s2=vadc>vhi?1:vadc<vlo?0:ser; if(s2!=ser){ser=s2;nsw++;ip*=ser?2:.5;}} n=ser?ntot:ntot/2;
  /* isolated stage */
  double lo=to[(int)(fmin(iL,39.9)*LT/40)]+n*n*0,vf=ser?3.4+.11*iL+.06*iL:1.7+.055*iL+.06*iL,vs=n*vb;
  double ibus=0,v_l;
  phH+=dt; if(phH>=Th){phH-=Th; act=1; ton=0; tcom=0; dutyS=duty; duty=0; ippkS=ippk; ippk=0; if(vcs<=.02||t<ven){act=0;} ip=-n*iL; }
  v_l=-vo-vf-.35e-0*0-iL*.05;
  if(act){ ton+=dt;
    if(ip<n*iL-1e-9&&tcom>=0){ ip+=dt*vb/llk; tcom+=dt; if(ip>=n*iL){ip=n*iL;tcom=-1;} }
    else { ip=n*iL; v_l=vs-n*iL*n*.13-vo-vf-iL*.05; lo+=n*n*llk; }
    double im=vb/lm*(ton-.2e-6); double cs=(fmax(ip,0)+fmax(im,0))*rcs+slope*ton;
    ibus=ip+fmax(im,0)*0; if(ip>ippk)ippk=ip;
    if((cs>=vcs&&ton>tmin)||phH>.95*Th){act=0;duty=ton/Th;}
  }
  iL+=dt*v_l/lo; if(iL<0)iL=0;
  /* output: C with ESR, film, load */
  double io=vo/r+vo/rbleed,icap=(vo-vC)/esr; vC+=dt*icap/co; vo+=dt*(iL-io-icap)/cf; if(vo<0)vo=0;
  double icb=id-ibus-(t>=0?8/390.:0); vb+=dt*icb/cbus;
  if(t>=t0){ eIn+=dt*fabs(vl)*il; eOut+=dt*vo*vo/r; iq+=dt*il*il; vq+=dt*vl*vl; if(vo>vomax)vomax=vo; if(vo<vomin)vomin=vo; if(iL>ilmax)ilmax=iL; if(ippk>ipmax)ipmax=ippk; if(vb<vbmin)vbmin=vb; if(vb>vbmax)vbmax=vb; if(il>imaxl)imaxl=il; ic2+=icb*icb; icn++; ico2+=icap*icap; ilrms+=iL;
   if(k%(long)dec==0)fprintf(f,"%.7f,%.2f,%.3f,%.2f,%.3f,%.3f,%.3f,%.3f,%.2f,%.4f,%.4f,%.4f,%.3f,%.3f\n",t,vl,vl<0?-il:il,vb,vcP,iL,vo,vo/r,ippkS,dem,fmin(vcv,5),fmin(vccx,5),iset_now,dutyS); }
 }
 double T=tend-t0; fclose(f);
 printf("%s: vo %.2f..%.2f iLmax %.2f iL_avg %.3f ipk %.1f vbus %.1f..%.1f PFC ipk %.1f Pin %.0f Pout %.0f PF %.4f Iin %.2f IcapBus %.2f IcapOut %.2f range moves %ld\n",v[1],vomin,vomax,ilmax,ilrms/icn,ipmax,vbmin,vbmax,imaxl,eIn/T,eOut/T,eIn/T/(sqrt(vq/T)*sqrt(iq/T)),sqrt(iq/T),sqrt(ic2/icn),sqrt(ico2/icn),nsw);
}
