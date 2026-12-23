"""Compile the patched aggregator and voter against RAM nodes. No platform I/O."""
from pathlib import Path
import subprocess
import sys
import tempfile

linux = Path(sys.argv[1])
q = linux/"drivers/interconnect/qcom"
bcm = (q/"bcm-voter.c").read_text()
rpm = (q/"icc-rpmh.c").read_text()
assert __debug__
source = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <limits.h>
#include <string.h>
typedef uint64_t u64;
typedef uint32_t u32;
#define QCOM_ICC_NUM_BUCKETS 3
#define QCOM_ICC_BUCKET_AMC 0
#define QCOM_ICC_BUCKET_WAKE 1
#define QCOM_ICC_TAG_ALWAYS 7
#define BIT(x) (1U<<(x))
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,y) ((x)=(y))
#define max_t(t,x,y) ((t)(x)>(t)(y)?(t)(x):(t)(y))
#define max(x,y) max_t(u64,x,y)
#define do_div(x,y) ((x)/=(y))
#define BCM_TCS_CMD_VOTE_MASK 16383
#define BCM_TCS_CMD(c,v,x,y) (((u32)(c)<<30)|((u32)(v)<<29)|((x)<<14)|(y))
#define EXPORT_SYMBOL_GPL(x)
struct qcom_icc_node {
 const char *name;
 u32 buswidth, channels;
 u64 sum_avg[3], max_peak[3];
 size_t num_bcms;
 void **bcms;
};
struct qcom_icc_bcm {
 struct qcom_icc_node *nodes[1];
 struct {u32 unit,width;} aux_data;
 int num_nodes,keepalive;
 u32 vote_scale, enable_mask;
 u64 vote_x[3],vote_y[3];
};
struct tcs_cmd {u32 data,addr; bool wait;};
struct qcom_icc_provider {void *voter;};
struct icc_node {struct qcom_icc_node *data; struct qcom_icc_provider *provider; u32 init_avg,init_peak;};
#define to_qcom_provider(x) (x)
static void qcom_icc_bcm_voter_add(void *v,void *b){assert(0);}
"""
source += rpm[rpm.index("static bool y2q_ready;"):rpm.index("EXPORT_SYMBOL_GPL(qcom_icc_aggregate)")]
source += bcm[bcm.index("static u64 bcm_div"):bcm.index('#include "bcm.inc"')]
source += r"""
static unsigned int run(const char *name, u32 peak, u32 concurrent, u32 initial, bool mask)
{
 bool ddr = !strcmp(name,"ebi"), cpu = !strcmp(name,"chm_apps");
 struct qcom_icc_node q={.name=name, .buswidth=ddr?4:cpu?32:16, .channels=cpu?2:4};
 struct qcom_icc_bcm bcm={.num_nodes=1,.nodes={&q},.vote_scale=1000,.enable_mask=8,
   .aux_data={ddr?2700000:4000000,ddr?16:64}};
 struct icc_node n={.data=&q,.init_avg=initial,.init_peak=initial};
 struct tcs_cmd cmd;
 u32 x=0,y=0;
 qcom_icc_pre_aggregate(&n);
 qcom_icc_aggregate(&n,0,0,peak,&x,&y);
 if(concurrent)qcom_icc_aggregate(&n,3,0,concurrent,&x,&y);
 if(mask)bcm_aggregate_mask(&bcm);else bcm_aggregate(&bcm);
 tcs_cmd_gen(&cmd,bcm.vote_x[0],bcm.vote_y[0],0,true,true);
 return cmd.data & ((1U<<28)-1);
}
int main(void)
{
 assert(run("ebi",0,0,INT_MAX,false)==(1U<<28)-1);
 assert(run("qns_llcc",0,0,INT_MAX,false)==(1U<<28)-1);
 assert(run("ebi",0,0,INT_MAX,true)==8);
 y2q_finite_floors();
 assert(run("other",0,0,INT_MAX,false)==(1U<<28)-1);
 assert(run("ebi",0,0,0,false)==0);
 assert(run("ebi",0,0,INT_MAX,false)==1183);
 assert(run("chm_apps",12895387,0,INT_MAX,false)==6447);
 assert(run("qns_llcc",12895387,0,INT_MAX,false)==12895);
 assert(run("qns_llcc",14927527,0,INT_MAX,false)==14927);
 assert(run("qns_llcc",14927527,15999172,INT_MAX,false)==15999);
 assert(run("ebi",6219104,0,INT_MAX,false)==9213);
 assert(run("ebi",7215251,0,INT_MAX,false)==10689);
 assert(run("ebi",7215251,0,INT_MAX,true)==8);
 puts("All 13 aggregator and AMC packing checks passed");
}
"""
with tempfile.TemporaryDirectory() as temp:
    out = Path(temp)/"votes"
    subprocess.run(["cc","-std=c11","-Wall","-Werror","-x","c","-","-o",out],input=source,text=True,check=True)
    subprocess.run([out],check=True,timeout=5)
