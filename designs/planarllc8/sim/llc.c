/* llc.c: switching-level time simulation of the half-bridge LLC and its loop (UCC25600 + TL431 + opto-coupler).
   The controller's burst mode is included (typical 350 and 330 kHz). Bridge node charge, body diodes and dead time are followed; the rectifier FETs switch at zero current with their on resistance.
   Parameters come as name=value; prints one line of results, or a trace with trace=1. dt fixed. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define P(n,v) static double n = v;
#define LIST X(vin,48) X(iout,10) X(rload,0) X(f,185e3) X(lm,7.0e-6) X(lr,1.93e-6) X(cr,0.4e-6) X(n,2) X(rp,0.030) X(rs,0.006) X(vb,0.0) X(coss,1.2e-9) \
 X(td,200e-9) X(co,73e-6) X(esr,0.001) X(cb,470e-6) X(rcb,0.018) X(t,3e-3) X(loop,0) X(trace,0) X(dt,2e-9) X(rtop,38.3e3) X(rbot,10e3) X(rz,6.8e3) X(cz,10e-9) X(chf,150e-12) \
 X(cff,1e-9) X(rff,1000) X(rled,2200) X(rbias,1000) X(ctr,1.5) X(fopto,30e3) X(r1,820) X(r2,1540) X(css,470e-9) X(i2,0) X(t2,1) X(t3,1) X(vin2,0) X(vo0,12) X(fast,0) X(inj,0) X(finj,5e3) X(tm,1e-3) X(gbw,1e6) \
 X(vc0,-1) X(rse,820) X(beta,150) X(vbe,0) X(vocmax,0) X(vtop,0) X(fbm,350e3) X(fbx,330e3) X(rtmax,0) X(r11,12e3)
#define X(n,v) P(n,v)
LIST
#undef X
int main(int c, char **a) {
  for (int i = 1; i < c; i++) { char *e = strchr(a[i], '='); *e = 0; double v = atof(e + 1);
#define X(k,d) if (!strcmp(a[i], #k)) k = v;
    LIST
#undef X
  }
  double vsw = 0, i = 0, im = 0, vc = vc0 < 0 ? vin / 2 : vc0, voc = 0, v19 = vc, vco = vo0, vcb = vo0, vo = vo0, tt = 0, ph = 0, fs = f, half = 0.5 / f, vss = loop ? 0 : 4, vk = loop ? vo0 : 5, xo = 0; int gate = 1, on = 1;
  if (loop && vo0 > 6) { vss = 4; vk = 8; }
  double s_t = 0, s_i2 = 0, s_is2 = 0, s_vo = 0, s_in = 0, s_im2 = 0, vmin = 99, vmax = -99, ipk = 0, impk = 0, vcmx = -99, vcmn = 99, ioff = 0, fsum = 0, zv = 0; long nn = 0, noff = 0; double ic = 0, is = 0, sn[2] = {0}, cs[2] = {0};
  long N = (long)(t / dt), tr = (long)(loop ? 1e-6 / dt : 10e-9 / dt); 
  double wq = 0, s_c1 = 0, s_c2 = 0;
  for (long k = 0; k < N; k++) {
    tt = k * dt; double vi = (vin2 && tt > t2 && tt < t3) ? vin2 : vin, io = (i2 && tt > t2 && tt < t3) ? i2 : iout; if (rload) io = vo / rload;
    if (vo < 1 && !rload) io *= vo;
    ph += dt;
    if (loop && k % 10 == 0) {                                  /* controller, 20 ns steps */
      double h = 10 * dt, vs = vo + inj * sin(2 * M_PI * finj * tt), ir = (vs - 2.495) / rtop - 2.495 / rbot; static double vff = 0, i0 = 0; if (!i0) { vff = vs - 2.495; i0 = 1; } if (cff > 0) { double iff = (vs - 2.495 - vff) / rff; vff += iff / cff * h; ir += iff; }
      /* TL431 as an integrator with its own band limit; compensation cz in series with rz, chf across both */
            static double qc = 0 , init = 0; if (!init) { qc = wq = vk - 2.495; init = 1; }
      
      
      /* node: v across network w; w = -(chf||(rz+cz)) driven by ir */
      double icz = (wq - qc) / rz; wq += (-ir - icz) / chf * h; qc += icz / cz * h; if (wq > vs - 2.495 + 0.0) wq = vs - 2.495; if (wq < 0) { wq = 0; if (qc < 0) qc = 0; }
      vk += (2.495 + wq - vk) * (1 - exp(-2 * M_PI * gbw * 0.2 * h));
      static double vl = -1; if (vl < 0) vl = vs; vl += (vs - vl) * h / 1e-3;    /* LED supply behind R19 and C32 */
      double il = ((fast ? vs : vl) - 1.15 - vk) / rled - 1.15 / rbias; if (il < 0) il = 0;
      double irt = 2.5 / r2, imx = (2.5 - 0.2) / r1, iop = il * ctr; if (iop > imx) iop = imx;
      xo += (iop - xo) * 2 * M_PI * fopto * h; irt += xo;
      double ih = rse > 0 ? fmin(2.5 - 0.62, 2.5 - vss + vbe) / rse : 0; if (ih < 0) ih = 0;     /* start-up helper Q5: extra RT current that fades as SS rises */
      irt += ih; vss += ((vss < 1.2 ? 175e-6 : 5e-6) - (rse > 0 && vss > 0.62 ? (vss - 0.62) / 22e3 / beta : 0)) / css * h; if (vss > 6) vss = 6; double ie = irt + (vss < 4 ? 1.81e-3 - vss / 2.2e3 : 0); if (vss < 4 && ie < irt) ie = irt;
      half = 6e-9 / ie + 150e-9; fs = 0.5 / half; if (irt > rtmax) rtmax = irt; { static int skip = 0; if (vss >= 4 && fs > fbm) skip = 1; if (fs < fbx) skip = 0; on = vss > 1.2 && !skip; }      /* UCC25600 burst mode: gates stop above fbm, start again below fbx */
      if (!on) { ph = 0; gate = 0; }     /* the low side always goes first */
    }
    if (ph >= half) { ph -= half; gate = !gate; if (tt > t - tm) { fsum += fs; noff++; } }
    int dead = ph < td;                                         /* dead time leads each half cycle */
    if (!on) dead = 1;
    if (!dead) { double v0 = gate ? vi : 0; if (fabs(vsw - v0) > 1 && tt > t - tm) zv = fmax(zv, fabs(vsw - v0)); vsw = v0 - i * 0.008 * (gate ? 1 : 1); }
    else { vsw -= i / (coss) * dt; if (vsw > vi + 0.8) vsw = vi + 0.8; if (vsw < -0.8) vsw = -0.8; }
    double il = i - im, dv = vsw - vc - i * rp, vp; is = n * il;
    double cond = 0;
    if (il > 1e-3) cond = 1; else if (il < -1e-3) cond = -1; else { double v = dv * lm / (lm + lr); if (v > n * vo) cond = 1; else if (v < -n * vo) cond = -1; }
    if (cond) { vp = cond * n * (vo + vb) + n * is * rs; double in = i + (dv - vp) / lr * dt, imn = im + vp / lm * dt; if ((in - imn) * cond < 0) { double m = (in * lr + imn * lm) / (lr + lm); in = imn = m; } i = in; im = imn; }
    else { double d = dv / (lm + lr) * dt; i += d; im = i; }
    vc += i / cr * dt; { double e = vc - v19, j = e > voc + 0.6 ? (e - voc - 0.6) / r11 : e < -0.6 ? (e + 0.6) / r11 : 0; v19 += j / 4.7e-9 * dt; voc += ((j > 0 ? j : 0) - voc / 1.2e3) / 68e-9 * dt; if (voc > vocmax) vocmax = voc; if (vo > vtop) vtop = vo; }   /* over-current sense */
     ic = fabs(n * (i - im)) - io; { double g1 = 1 / esr, g2 = 1 / rcb; vo = (ic + vco * g1 + vcb * g2) / (g1 + g2); double i1 = (vo - vco) * g1, i2b = (vo - vcb) * g2; vco += i1 / co * dt; vcb += i2b / cb * dt; if (tt > t - tm) { s_c1 += i1 * i1 * dt; s_c2 += i2b * i2b * dt; } if (vco < 0) vco = 0; }
    if (!trace && tt > t - tm) {
      s_t += dt; s_i2 += i * i * dt; s_is2 += is * is * dt; s_im2 += im * im * dt; s_vo += vo * dt; if (!dead && gate) s_in += i * dt; nn++;
      if (fabs(i) > ipk) ipk = fabs(i); if (fabs(im) > impk) impk = fabs(im); if (vc > vcmx) vcmx = vc; if (vc < vcmn) vcmn = vc; if (vo < vmin) vmin = vo; if (vo > vmax) vmax = vo;
      if (inj) { double w = 2 * M_PI * finj * tt; sn[0] += vo * sin(w); cs[0] += vo * cos(w); double vs = vo + inj * sin(w); sn[1] += vs * sin(w); cs[1] += vs * cos(w); }
      if (ph >= half - dt) ioff = fabs(i);
    }
    if (trace && k % (long)tr == 0 && tt > t - tm) printf("%.8e %.4f %.4f %.4f %.4f %.4f %.1f %.3f\n", tt, vsw, i, im, is, vo, fs, vc);
  }
  if (!trace) { printf("vo %.4f fs %.0f irms %.3f isrms %.3f imrms %.3f ipk %.2f impk %.2f vcmax %.1f vcmin %.1f ripple_mV %.1f pin %.2f ioff %.2f hard_V %.1f icer %.2f ipoly %.2f vk %.2f vocmax %.3f vtop %.3f rtmax_mA %.2f", s_vo / s_t, noff ? fsum / noff : fs, sqrt(s_i2 / s_t), sqrt(s_is2 / s_t), sqrt(s_im2 / s_t), ipk, impk, vcmx, vcmn, (vmax - vmin) * 1e3, vin * s_in / s_t, ioff, zv, sqrt(s_c1 / s_t), sqrt(s_c2 / s_t), vk, vocmax, vtop, rtmax * 1e3);
    if (inj) printf(" bode %.6e %.6e %.6e %.6e", sn[0], cs[0], sn[1], cs[1]); printf("\n"); }
  return 0;
}
