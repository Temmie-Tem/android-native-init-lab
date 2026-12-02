/* Exercise the exact reset gate under modeled ownership/MMIO. The helper
 * cannot release DMA or make a return disposition regardless of reset result. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef uint32_t u32;
struct device { void *of_node; };
struct platform_device { struct device dev; };
struct reset_control { int id; };
struct regmap { int id; };
struct iommu_domain { int id; };
struct resource { unsigned long start, size; };
struct of_phandle_args {int args_count; u32 args[2]; void *np;};
struct y2q_owned { int hci; bool stuck_hce; };
#define GCC_UFS_PHY_BCR 33
static struct platform_device gcc;
static struct regmap map;
static struct reset_control line;
static struct iommu_domain dom;
static const char *problem;
static unsigned int refs, reads, asserts;
static bool is(const char *s) {return !strcmp(s,problem);}
static int of_property_match_string(void *n,const char *p,const char *q)
{assert(n && !strcmp(p,"reset-names") && !strcmp(q,"rst"));return 0;}
static int of_parse_phandle_with_args(void *n,const char *p,const char *cells,int index,struct of_phandle_args *a)
{assert(n && !strcmp(p,"resets") && !strcmp(cells,"#reset-cells") && !index);a->args_count=1;
 a->args[0]=is("wrong-line")?32:33;a->np=n;refs++;return 0;}
static bool of_device_is_compatible(void *n,const char *s) {assert(n && !strcmp(s,"qcom,gcc-sm8250"));return true;}
static int of_address_to_resource(void *n,int i,struct resource *r)
{assert(n && !i);r->start=is("wrong-gcc")?0x200000:0x100000;r->size=0x100000;return 0;}
#define resource_size(r) ((r)->size)
static struct platform_device *of_find_device_by_node(void *n) {assert(n);return &gcc;}
static void of_node_put(void *n){assert(n && refs);refs--;}
static struct reset_control *devm_reset_control_get_exclusive(struct device *d,const char *s)
{assert(d && !strcmp(s,"rst"));return is("no-reset")?NULL:&line;}
#define IS_ERR_OR_NULL(p) (!(p))
static struct regmap *dev_get_regmap(struct device *d,void *name)
{assert(d==&gcc.dev && !name);return &map;}
static int regmap_read(struct regmap *m,unsigned int reg,unsigned int *value)
{assert(m==&map && reg==0x77000);reads++;if (is("read-fail") || (asserts && is("unreadable"))) return -EIO;
 *value=is("already-set") || (asserts && !is("write-lost"));return 0;}
static int reset_control_assert(struct reset_control *r)
{assert(r==&line && !asserts);asserts++;return is("assert-error") ? -EIO : 0;}
static struct iommu_domain *iommu_get_domain_for_dev(struct device *d){assert(d);return is("domain-lost")?NULL:&dom;}
static bool owned_version(struct y2q_owned *t){assert(t);return !is("version-lost");}
static bool swap_controls(int *h,int run,bool issued){assert(h && !run && issued);return !is("run-lost");}
static bool owned_no_foreign_work(int *h){assert(h);return !is("foreign");}
#define dev_err(dev, ...) do {assert(dev);printf(__VA_ARGS__);} while (0)
#include "checked-reset.h"
int main(int argc,char **argv) {
	assert(argc==2);problem=argv[1];
	struct device dev={.of_node=&dev}; struct y2q_reset reset={0};
	struct y2q_owned trial={.stuck_hce=!is("not-stuck")};
	bool acquired=y2q_reset_acquire(&dev,&reset);
	bool absent=is("wrong-line")||is("wrong-gcc")||is("no-reset")||is("read-fail")||is("already-set");
	assert(!refs && acquired!=absent);
	if (acquired) y2q_assert_stuck_reset(&dev,&trial,&dom,&reset);
	bool expected=acquired && trial.stuck_hce && !is("domain-lost") && !is("version-lost") &&
		      !is("run-lost") && !is("foreign");
	assert(asserts==(unsigned int)expected);
	if (expected) assert(reads==3);
	return 0;
}
