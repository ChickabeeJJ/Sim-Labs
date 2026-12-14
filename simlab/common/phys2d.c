/* Small deterministic 2D ball engine (balls vs balls vs capsule walls), used by the 2D
 * templates and by the 2.5D Blender templates (physics solved here, keyframed in Blender).
 *
 * Balls: position, velocity, radius, inverse mass (0 = pinned), active flag.
 * Walls: capsules (segment + radius) that may move (their velocity is used for bounces).
 * Solver: sub-stepped semi-implicit Euler, impulse contacts with restitution and friction,
 * uniform-grid broad phase for both balls and walls. Single-threaded, so results are
 * bit-identical between runs (Pixel Reveal relies on that).
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int n; int *cell; int *start; int *items; int cap_cells; int cap_items; } Grid;
static Grid gb = {0}, gs = {0};

static void grid_need(Grid *g, int cells, int items) {
    if (cells + 1 > g->cap_cells) { g->cap_cells = cells + 1; g->start = realloc(g->start, sizeof(int) * g->cap_cells); }
    if (items > g->cap_items) { g->cap_items = items; g->items = realloc(g->items, sizeof(int) * items); g->cell = realloc(g->cell, sizeof(int) * items); }
}

/* event buffer: (ball, kind, other) ints + speed doubles. kind 0 = wall, 1 = ball */
static int add_ev(int *ev, double *evs, int *nev, int evmax, int i, int kind, int other, double sp) {
    if (*nev >= evmax) return 0;
    ev[3 * *nev] = i; ev[3 * *nev + 1] = kind; ev[3 * *nev + 2] = other; evs[*nev] = sp; (*nev)++;
    return 1;
}

int step(int n, double *x, double *y, double *vx, double *vy, double *wv, double *ang, const double *r, const double *im,
         const unsigned char *active,
         int ns, const double *seg, const double *segm,   /* seg: ns*7 x0 y0 x1 y1 rad vx vy; segm: ns*2 restitution friction */
         double gx, double gy, double dt, int substeps, int iters,
         double ccx, double ccy, double cgm, double csoft,   /* optional central attractor (cgm=0 off) */
         double e_ball, double mu_ball, double damping, double ev_min,
         int *ev, double *evs, int evmax)
{
    int nev = 0;
    double h = dt / substeps;
    double rmax = 1;
    double xmin = 1e30, ymin = 1e30, xmax = -1e30, ymax = -1e30;
    for (int i = 0; i < n; i++) if (active[i]) { if (r[i] > rmax) rmax = r[i]; }
    /* ---- static grid (rebuilt per call; walls may move between calls) */
    double scs = 48.0;
    double sx0 = 1e30, sy0 = 1e30, sx1 = -1e30, sy1 = -1e30;
    for (int k = 0; k < ns; k++) {
        const double *s = seg + 7 * k; double pad = s[4] + rmax + 2;
        double a0 = fmin(s[0], s[2]) - pad, a1 = fmax(s[0], s[2]) + pad, b0 = fmin(s[1], s[3]) - pad, b1 = fmax(s[1], s[3]) + pad;
        if (a0 < sx0) sx0 = a0; if (a1 > sx1) sx1 = a1; if (b0 < sy0) sy0 = b0; if (b1 > sy1) sy1 = b1;
    }
    int sgw = 1, sgh = 1, sentries = 0;
    if (ns > 0) {
        sgw = (int)((sx1 - sx0) / scs) + 1; sgh = (int)((sy1 - sy0) / scs) + 1;
        if ((long)sgw * sgh > 4000000) { scs *= sqrt((double)sgw * sgh / 4000000.0) + 1; sgw = (int)((sx1 - sx0) / scs) + 1; sgh = (int)((sy1 - sy0) / scs) + 1; }
        for (int pass = 0; pass < 2; pass++) {
            if (pass == 1) {
                grid_need(&gs, sgw * sgh, sentries);
                int acc = 0; for (int c = 0; c < sgw * sgh; c++) { int t = gs.start[c]; gs.start[c] = acc; acc += t; } gs.start[sgw * sgh] = acc;
            } else { grid_need(&gs, sgw * sgh, 1); memset(gs.start, 0, sizeof(int) * (sgw * sgh + 1)); }
            int *fill = pass ? calloc(sgw * sgh, sizeof(int)) : NULL;
            for (int k = 0; k < ns; k++) {
                const double *s = seg + 7 * k; double pad = s[4] + rmax + 2;
                int c0 = (int)((fmin(s[0], s[2]) - pad - sx0) / scs), c1 = (int)((fmax(s[0], s[2]) + pad - sx0) / scs);
                int r0 = (int)((fmin(s[1], s[3]) - pad - sy0) / scs), r1 = (int)((fmax(s[1], s[3]) + pad - sy0) / scs);
                if (c0 < 0) c0 = 0; if (r0 < 0) r0 = 0; if (c1 >= sgw) c1 = sgw - 1; if (r1 >= sgh) r1 = sgh - 1;
                for (int rr = r0; rr <= r1; rr++) for (int cc = c0; cc <= c1; cc++) {
                    int c = rr * sgw + cc;
                    if (pass == 0) { gs.start[c]++; sentries++; }
                    else gs.items[gs.start[c] + fill[c]++] = k;
                }
            }
            if (fill) free(fill);
        }
    }
    double bcs = 2 * rmax + 1e-6;
    static double *px = NULL, *py = NULL, *ux = NULL, *uy = NULL; static int pcap = 0;
    if (n > pcap) { pcap = n + 1024; px = realloc(px, 8 * pcap); py = realloc(py, 8 * pcap); ux = realloc(ux, 8 * pcap); uy = realloc(uy, 8 * pcap); }
    for (int sub = 0; sub < substeps; sub++) {
        double damp = 1.0 - damping * h;
        /* predict (position-based: velocity is re-derived from the corrected positions, which
           keeps tall piles of thousands of balls calm) */
        for (int i = 0; i < n; i++) {
            px[i] = x[i]; py[i] = y[i];
            if (!active[i] || im[i] == 0) { ux[i] = uy[i] = 0; continue; }
            double ax = gx, ay = gy;
            if (cgm != 0) {
                double dx = ccx - x[i], dy = ccy - y[i], d2 = dx * dx + dy * dy + csoft * csoft, d = sqrt(d2);
                ax += cgm * dx / (d2 * d); ay += cgm * dy / (d2 * d);
            }
            ux[i] = (vx[i] + ax * h) * damp; uy[i] = (vy[i] + ay * h) * damp;
            x[i] += ux[i] * h; y[i] += uy[i] * h;
            wv[i] *= damp; ang[i] += wv[i] * h;
        }
        /* ---- ball grid */
        xmin = 1e30; ymin = 1e30; xmax = -1e30; ymax = -1e30;
        int na = 0;
        for (int i = 0; i < n; i++) if (active[i] && fabs(x[i]) < 20000 && fabs(y[i]) < 20000) {
            na++; if (x[i] < xmin) xmin = x[i]; if (x[i] > xmax) xmax = x[i]; if (y[i] < ymin) ymin = y[i]; if (y[i] > ymax) ymax = y[i];
        }
        int gw = 1, gh = 1;
        if (na > 0) {
            xmin -= bcs; ymin -= bcs;
            gw = (int)((xmax - xmin) / bcs) + 2; gh = (int)((ymax - ymin) / bcs) + 2;
            if ((long)gw * gh > 4000000) { gw = gh = 0; }
        }
        int use_grid = na > 1 && gw > 0;
        if (use_grid) {
            grid_need(&gb, gw * gh, n);
            memset(gb.start, 0, sizeof(int) * (gw * gh + 1));
            for (int i = 0; i < n; i++) {
                if (!active[i] || !(fabs(x[i]) < 20000 && fabs(y[i]) < 20000)) { gb.cell[i] = -1; continue; }
                int c = (int)((y[i] - ymin) / bcs) * gw + (int)((x[i] - xmin) / bcs);
                gb.cell[i] = c; gb.start[c + 1]++;
            }
            for (int c = 0; c < gw * gh; c++) gb.start[c + 1] += gb.start[c];
            int *fill = calloc(gw * gh, sizeof(int));
            for (int i = 0; i < n; i++) if (gb.cell[i] >= 0) gb.items[gb.start[gb.cell[i]] + fill[gb.cell[i]]++] = i;
            free(fill);
        }
        /* pass 0..iters-1: position projection.  last pass (vel=1): velocities + restitution/friction */
        for (int it = 0; it <= iters; it++) {
            int vel = (it == iters);
            if (vel) for (int i = 0; i < n; i++) if (active[i] && im[i] > 0) {
                vx[i] = (x[i] - px[i]) / h; vy[i] = (y[i] - py[i]) / h;
                /* overlap corrections must not turn into launch speed: keep at most the predicted
                   speed plus a little (balls that were squeezed apart just separate calmly) */
                double s0 = sqrt(ux[i] * ux[i] + uy[i] * uy[i]) + 120.0, s1 = sqrt(vx[i] * vx[i] + vy[i] * vy[i]);
                if (s1 > s0) { vx[i] *= s0 / s1; vy[i] *= s0 / s1; }
            }
            if (use_grid) for (int i = 0; i < n; i++) {
                if (!active[i] || gb.cell[i] < 0) continue;
                int ci = gb.cell[i] % gw, ri = gb.cell[i] / gw;
                for (int dr = -1; dr <= 1; dr++) for (int dc = -1; dc <= 1; dc++) {
                    int cc = ci + dc, rr = ri + dr;
                    if (cc < 0 || rr < 0 || cc >= gw || rr >= gh) continue;
                    int c = rr * gw + cc;
                    for (int q = gb.start[c]; q < gb.start[c + 1]; q++) {
                        int j = gb.items[q];
                        if (j <= i) continue;
                        double dx = x[j] - x[i], dy = y[j] - y[i], rs = r[i] + r[j];
                        double d2 = dx * dx + dy * dy;
                        double slop = vel ? 0.75 : 0.0;
                        if (d2 >= (rs + slop) * (rs + slop)) continue;
                        double w = im[i] + im[j]; if (w <= 0) continue;
                        double d = sqrt(d2), nx, ny;
                        if (d < 1e-9) { nx = 1; ny = 0; d = 0; } else { nx = dx / d; ny = dy / d; }
                        if (!vel) {
                            double ov = rs - d;
                            x[i] -= nx * ov * im[i] / w; y[i] -= ny * ov * im[i] / w;
                            x[j] += nx * ov * im[j] / w; y[j] += ny * ov * im[j] / w;
                        } else {
                            double v0 = (ux[j] - ux[i]) * nx + (uy[j] - uy[i]) * ny;   /* approach before the solve */
                            double vn = (vx[j] - vx[i]) * nx + (vy[j] - vy[i]) * ny;
                            double tgt = (v0 < -40.0) ? -e_ball * v0 : vn;
                            if (tgt < vn && v0 >= -40.0) tgt = vn;
                            double dv = tgt - vn;
                            if (v0 < -40.0 && dv > 0) {
                                vx[i] -= dv * nx * im[i] / w; vy[i] -= dv * ny * im[i] / w;
                                vx[j] += dv * nx * im[j] / w; vy[j] += dv * ny * im[j] / w;
                            }
                            /* friction with spin (solid spheres, I = 0.4 m r^2): kill a share of the
                               contact-point slip; that both brakes sliding and sets balls rolling */
                            double tx = -ny, ty = nx;
                            double slip = (vx[j] - vx[i]) * tx + (vy[j] - vy[i]) * ty - wv[j] * r[j] - wv[i] * r[i];
                            double kk = 3.5 * w; double fr = mu_ball; if (fr > 1) fr = 1;
                            double Jt = -slip / kk * fr;
                            vx[i] -= Jt * im[i] * tx; vy[i] -= Jt * im[i] * ty;
                            vx[j] += Jt * im[j] * tx; vy[j] += Jt * im[j] * ty;
                            wv[i] -= Jt * im[i] / (0.4 * r[i]); wv[j] -= Jt * im[j] / (0.4 * r[j]);
                            if (-v0 > ev_min) add_ev(ev, evs, &nev, evmax, i, 1, j, -v0);
                        }
                    }
                }
            }
            if (ns > 0) for (int i = 0; i < n; i++) {
                if (!active[i] || im[i] == 0) continue;
                int cc = (int)((x[i] - sx0) / scs), rr = (int)((y[i] - sy0) / scs);
                if (cc < 0 || rr < 0 || cc >= sgw || rr >= sgh) continue;
                int c = rr * sgw + cc;
                for (int q = gs.start[c]; q < gs.start[c + 1]; q++) {
                    int k = gs.items[q]; const double *s = seg + 7 * k;
                    double ex = s[2] - s[0], ey = s[3] - s[1], L2 = ex * ex + ey * ey;
                    double t = L2 > 0 ? ((x[i] - s[0]) * ex + (y[i] - s[1]) * ey) / L2 : 0;
                    if (t < 0) t = 0; if (t > 1) t = 1;
                    double qx = s[0] + t * ex, qy = s[1] + t * ey;
                    double dx = x[i] - qx, dy = y[i] - qy, rs = r[i] + s[4];
                    double d2 = dx * dx + dy * dy;
                    double slop = vel ? 0.75 : 0.0;
                    if (d2 >= (rs + slop) * (rs + slop)) continue;
                    double d = sqrt(d2), nx, ny;
                    if (d < 1e-9) { nx = -ey; ny = ex; double l = sqrt(nx * nx + ny * ny) + 1e-12; nx /= l; ny /= l; } else { nx = dx / d; ny = dy / d; }
                    if (!vel) {
                        x[i] += nx * (rs - d) + s[5] * 0; y[i] += ny * (rs - d);
                    } else {
                        double v0 = (ux[i] - s[5]) * nx + (uy[i] - s[6]) * ny;
                        double vn = (vx[i] - s[5]) * nx + (vy[i] - s[6]) * ny;
                        if (vn < 0) { vx[i] -= vn * nx; vy[i] -= vn * ny; vn = 0; }
                        if (v0 < -40.0) { double tgt = -segm[2 * k] * v0; if (tgt > vn) { vx[i] += (tgt - vn) * nx; vy[i] += (tgt - vn) * ny; } }
                        double tx = -ny, ty = nx;
                        double slip = (vx[i] - s[5]) * tx + (vy[i] - s[6]) * ty - wv[i] * r[i];
                        double f = segm[2 * k + 1]; if (f > 1) f = 1;
                        double Jt = -slip / (3.5 * im[i]) * f;
                        vx[i] += Jt * im[i] * tx; vy[i] += Jt * im[i] * ty;
                        wv[i] -= Jt * im[i] / (0.4 * r[i]);
                        if (-v0 > ev_min) add_ev(ev, evs, &nev, evmax, i, 0, k, -v0);
                    }
                }
            }
        }
    }
    return nev;
}
