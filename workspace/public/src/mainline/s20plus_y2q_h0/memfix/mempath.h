// SPDX-License-Identifier: GPL-2.0
#ifndef _Y2Q_MEMPATH_H
#define _Y2Q_MEMPATH_H
#include <linux/types.h>
#include <soc/qcom/tcs.h>
struct device;
enum { MF_SH4, MF_SH0, MF_MC0, MF_ACV, MF_NUM };
int mf_index(u32 resource);
int mf_read(const struct device *dev, u32 resource, u32 *data);
void mf_complete(int i, u32 sent, u32 echo, u32 status, bool wait, bool same);
int mf_begin(void);
int mf_stage(unsigned int stage);
int mf_check(unsigned int stage);
int mf_sample(void);
void mf_release(void);
#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
void mf_simulate(bool dram, u32 peak);
#endif
#endif
