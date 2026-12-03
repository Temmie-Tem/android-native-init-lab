/* Only linked into the fixed built-in board configuration. No external I/O. */
#ifndef Y2Q_SE0_BIND_H
#define Y2Q_SE0_BIND_H
#include <linux/of.h>
#include <linux/platform_device.h>

void y2q_se0_select(struct device_node *node);
bool y2q_se0_node(const struct device_node *node);
void y2q_se0_create(unsigned int phase, unsigned int resource, int result);
unsigned int y2q_se0_resource(const struct platform_device *pdev);
void y2q_se0_match(int result);
void y2q_se0_binding(unsigned int phase, int result);
void y2q_se0_supplier(struct fwnode_handle *supplier);

static inline bool y2q_se0_driver(const struct device *dev, const struct device_driver *drv)
{
	return y2q_se0_node(dev->of_node) && drv && !strcmp(drv->name, "geni_i2c");
}
#endif
