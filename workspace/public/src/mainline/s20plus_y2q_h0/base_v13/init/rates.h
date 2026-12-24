// SPDX-License-Identifier: GPL-2.0
/* Stock CPU to LLCC thresholds in kHz and MiB/s. */
struct point { u32 cpu, rate; };
static const struct point rates_0_1[] = { {300000,2288}, {787200,4577}, {1516800,7110}, {1804800,9155}, {0,0} };
static const struct point rates_4_1[] = { {300000,2288}, {710400,4577}, {1056000,7110}, {1286400,9155}, {1862400,12298}, {2419200,14236}, {2841600,15258}, {0,0} };
