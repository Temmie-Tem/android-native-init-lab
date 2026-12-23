/* SPDX-License-Identifier: GPL-2.0 */
#ifndef Y2Q_LADDER_H
#define Y2Q_LADDER_H
struct device;
void ladder_start(void);
void ladder(const char *phase, const char *edge, int rc);
void ladder_device(struct device *dev, const char *name, const char *edge, int rc);
void ladder_genpd(const char *edge, int rc);
void ladder_genpd_begin(void);
void ladder_finish(void);
unsigned int ladder_period(void);
unsigned long long ladder_hz(unsigned int ps);
int ladder_llcc(void);
#endif
