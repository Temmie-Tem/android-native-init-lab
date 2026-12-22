// SPDX-License-Identifier: GPL-2.0-only
/* VM-only test module. No PCI device, MMIO, firmware or network required. */
#include <crypto/sha2.h>
#include <linux/hex.h>
#include <linux/module.h>
#include <linux/unaligned.h>
#include <linux/of.h>
#include <linux/pci.h>
#include <linux/etherdevice.h>
#include <brcm_hw_ids.h>
#include <linux/firmware.h>
#include "firmware.h"
#include "y2q.h"

/* Compile the actual parser with no platform address override. */
#define eth_platform_get_mac_address(...) (-ENODEV)
#define brcmf_dbg(...) do { } while (0)
#define release_firmware(...) do { } while (0)
#define bcm47xx_nvram_get_contents(...) NULL
#define bcm47xx_nvram_release_contents(...) do { } while (0)
#define brcmf_fw_nvram_from_efi(...) NULL
#include "nvram.inc"

static unsigned int checks;
#define CHECK(expr) do { if (!(expr)) { \
	pr_err("Y2Q test failed at %d\n", __LINE__); return -EINVAL; \
} checks++; } while (0)

static int check_frames(void)
{
	/* Cover all four alignments, comments, CRLF, word count and complement. */
	static const char input[] = "# test\r\nboardrev=3\r\nx=1234\n";
	static const char expected[] = "boardrev=3\0x=1234";

	for (unsigned int i = 0; i < 4; i++) {
		char sample[sizeof(input)];
		u32 used = sizeof(expected) - i, n = roundup(used, 4) + 4;
		u32 words = n / 4, size = 0;
		u8 *out;
		bool ok;

		memcpy(sample, input, sizeof(input));
		sample[sizeof(input) - 2 - i] = '\n';
		sample[sizeof(input) - 1 - i] = 0;
		out = brcmf_fw_nvram_strip(sample, strlen(sample), &size, 0, 0, NULL, true);
		ok = out && size == n + 4 && !memcmp(out, expected, used - 1) &&
		     !memchr_inv(out + used - 1, 0, n - used + 1) &&
		     get_unaligned_le32(out + n) == ((~words << 16) | words);
		kfree(out);
		CHECK(ok);
	}
	return 0;
}

static int check_request(void)
{
	char data[] = "boardrev=3\n";
	struct firmware fw = { .size = strlen(data), .data = data };
	struct brcmf_fw_request *req __free(kfree) = kzalloc_flex(*req, items, 1);
	struct brcmf_fw ctx = { .req = req };
	bool ok;

	if (!req)
		return -ENOMEM;
	req->n_items = 1;
	req->items[0].y2q_nvram_size = fw.size;
	CHECK(brcmf_fw_request_nvram_done(NULL, &ctx) == -EINVAL);
	fw.size--;
	CHECK(brcmf_fw_request_nvram_done(&fw, &ctx) == -EINVAL);
	fw.size++;
	data[fw.size - 1] = ' ';
	CHECK(brcmf_fw_request_nvram_done(&fw, &ctx) == -EINVAL);
	data[fw.size - 1] = '\n';
	data[0] = 0;
	CHECK(brcmf_fw_request_nvram_done(&fw, &ctx) == -EINVAL);
	data[0] = 'b';
	ok = !brcmf_fw_request_nvram_done(&fw, &ctx) && req->items[0].nv_data.len == 20;
	kfree(req->items[0].nv_data.data);
	CHECK(ok);
	return 0;
}

static int check_station(void)
{
	struct cfg80211_connect_params s = {};
	struct cfg80211_crypto_settings *c = &s.crypto;
	u8 dummy = 0;

	c->n_akm_suites = 1;
	c->akm_suites[0] = WLAN_AKM_SUITE_PSK;
	c->wpa_versions = NL80211_WPA_VERSION_2;
	CHECK(y2q_connect_ok(&s, false));
	c->psk = &dummy;
	CHECK(!y2q_connect_ok(&s, true));
	c->psk = NULL;
	c->akm_suites[0] = WLAN_AKM_SUITE_SAE;
	CHECK(!y2q_connect_ok(&s, true));
	c->sae_pwd = &dummy;
	c->sae_pwd_len = 1;
	CHECK(!y2q_connect_ok(&s, true));
	s.mfp = NL80211_MFP_REQUIRED;
	CHECK(!y2q_connect_ok(&s, false));
	CHECK(y2q_connect_ok(&s, true));
	c->wpa_versions = NL80211_WPA_VERSION_3;
	CHECK(y2q_connect_ok(&s, true));
	c->n_akm_suites = 2;
	CHECK(!y2q_connect_ok(&s, true));
	return 0;
}

static int __init y2q_test(void)
{
	static const char duplicate[] = Y2Q_BOARD "\0" Y2Q_BOARD;
	static const char conflict[] = Y2Q_BOARD "\0samsung,y2q-1rh_es42_b1";
	static const char digest[] =
		"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
	struct firmware sample = { .data = (const u8 *)"abc", .size = 3 };
	struct device_driver *driver;
	struct pci_driver *pci;
	const struct pci_device_id *id;
	struct pci_dev *stub;
	int rc;

	if (!of_machine_is_compatible("linux,dummy-virt"))
		return -ENODEV;
	CHECK(y2q_chip_matches(0x4475, 0x4375, 5));
	CHECK(!y2q_chip_matches(0x449d, 0x4375, 5));
	CHECK(!y2q_chip_matches(0x4475, 43752, 5));
	CHECK(!y2q_chip_matches(0x4475, 0x4375, 4));
	CHECK(!y2q_chip_matches(0x4475, 0x4375, 6));
	CHECK(y2q_function(0x028000, 5));
	CHECK(!y2q_function(0x028001, 5));
	CHECK(!y2q_function(0x028000, 4));
	CHECK(y2q_file_matches(&sample, digest));
	sample.data = (const u8 *)"abd";
	CHECK(!y2q_file_matches(&sample, digest));
	CHECK(!y2q_file_matches(NULL, digest));
	CHECK(y2q_select(Y2Q_BOARD, sizeof(Y2Q_BOARD)));
	CHECK(!strcmp(Y2Q_SUFFIX, ".samsung,y2q-CS01_semco_b1.txt"));
#define REFUSE(board) CHECK(!y2q_select(board, sizeof(board)))
	REFUSE("samsung,y2q-1rh_es41_b1");
	REFUSE("samsung,y2q-1rh_es42_b1");
	REFUSE("samsung,y2q-1rh_es43_b1");
	REFUSE("samsung,y2q-semco_sem_e43_cs51");
	REFUSE("samsung,y2q-CS01_semco_b1");
#undef REFUSE
	CHECK(!y2q_select(NULL, 0));
	CHECK(!y2q_select("", 1));
	CHECK(!y2q_select(Y2Q_BOARD, strlen(Y2Q_BOARD)));
	CHECK(!y2q_select(duplicate, sizeof(duplicate)));
	CHECK(!y2q_select(conflict, sizeof(conflict)));
	CHECK(!y2q_select("samsung,y2q", sizeof("samsung,y2q")));
	CHECK(!y2q_select("samsung,y2q-1rh_es42_b0", sizeof("samsung,y2q-1rh_es42_b0")));
	/* One stock-sized tail, exactly full, then one byte over. */
	CHECK(Y2Q_SEED_BYTES == 128);
	CHECK(y2q_ram_fits(0x370000, 0x170000, 0x200000, 0x200000,
			    0x200000 - 9948, 9812 + Y2Q_SEED_BYTES + 8));
	CHECK(!y2q_ram_fits(0x370000, 0x170000, 0x200000, 0x200000,
			     0x200000 - 9947, 9812 + Y2Q_SEED_BYTES + 8));
	CHECK(!y2q_ram_fits(0x36ffff, 0x170000, 0x200000, 0x200000, 4, 256));
	CHECK(!y2q_ram_fits(0x400000, 0x200000, 0x200000, 0x200000, 4, 256));
	CHECK(!y2q_ram_fits(0x400000, 0x170000, 0x200000, 0x200004, 4, 256));
	CHECK(!y2q_ram_fits(0x400000, 0x170000, 0x200000, 0x180000, 4, 256));
	CHECK(!y2q_ram_fits(0x400000, 0x170000, 0x200000, 0, 4, 256));
	CHECK(!y2q_ram_fits(0x400000, 0x170000, 0x200000, 0x200000, 4, SIZE_MAX));
	if (check_frames() || check_request() || check_station())
		return -EINVAL;

	/* Isolated single loader. No device is published or handed to PCI core. */
	driver = driver_find("brcmfmac", &pci_bus_type);
	CHECK(driver);
	pci = to_pci_driver(driver);
	stub = kzalloc(sizeof(*stub), GFP_KERNEL);
	if (!stub)
		return -ENOMEM;
	stub->vendor = 0x14e4;
	stub->device = 0x4475;
	stub->revision = 5;
	stub->class = PCI_CLASS_NETWORK_OTHER << 8;
	id = pci_match_id(pci->id_table, stub);
	rc = id ? pci->probe(stub, id) : -ENOENT;
	kfree(stub);
	CHECK(id && rc == -ENODEV);
	pr_info("Y2Q PASS checks=%u pci=registered stub=refused rc=%d\n", checks, rc);
	return 0;
}
module_init(y2q_test);
MODULE_DESCRIPTION("y2q VM-only parser and PCI refusal tests");
MODULE_LICENSE("GPL");
