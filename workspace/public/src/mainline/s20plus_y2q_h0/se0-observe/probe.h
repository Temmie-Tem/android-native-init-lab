/* One RAM word per built-in driver. The module parameter is read-only. */
#include <linux/moduleparam.h>
static unsigned int se0_word;

static int se0_show(char *buf, const struct kernel_param *param)
{
	return sysfs_emit(buf, "%u\n", READ_ONCE(se0_word));
}

static const struct kernel_param_ops se0_ops = { .get = se0_show };
module_param_cb(se0_state, &se0_ops, NULL, 0444);

static unsigned int *se0_target(struct platform_device *pdev, resource_size_t address)
{
	struct resource *res = platform_get_resource(pdev, IORESOURCE_MEM, 0);

	return res && res->start == address && of_machine_is_compatible("samsung,y2q")
		? &se0_word : NULL;
}

static void se0_mark(unsigned int *word, unsigned int phase, unsigned int proto)
{
	if (word)
		WRITE_ONCE(*word, (phase << 24) | ((proto & 255) << 16) | 65535);
}

static int se0_finish(unsigned int *word, int result)
{
	if (word) {
		unsigned int rc = (result <= 0 && result >= -4095) ? -result : 65534;
		WRITE_ONCE(*word, (READ_ONCE(*word) & 0xffff0000U) | rc);
	}
	return result;
}
