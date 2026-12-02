"""Exact SMP successor image, goal evidence and its two authenticated CPU witnesses.

The SMP child reuses the base-v1 installed-root, SSH and final-gate exchange on
the same boot. Only the Image (one removed ``maxcpus=1`` token), the two CPU
witnesses and the read-only cpufreq/TSENS diagnostic differ.
"""
from pathlib import Path

import s22plus_mainline_base_v1 as base_v1
import s22plus_mainline_profile_v1 as profile
from s22plus_mainline_task_v1 import source_paths
from s22plus_native_records_v3 import canonical, pin, private_path, read, require, verify

POLICY = profile.SMP_POLICY
SCOPE = 'S22PLUS_MAINLINE_GOAL_KERNEL_SMP_V1'
QUALIFICATION = 's22plus-mainline-smp-v1-qualification-v1'
MANIFEST_SCHEMA = 's22plus-installed-smp-v1'
AP_SHA = '2e76657f19bcaeca1275f75c27b06740d305823eea1925348a4503c10e3a9c87'
BOOT_SHA = 'a30c1898150bb3884a890b4cbe5b52564fe3be4ee77119be9a02de57a30c74ab'
STATIC_SHA = '700618d77fd486b8ca4bdb776e1e7dd68cc2cbef3f78a78f1aaf42d279344a48'
PACKAGE_SHA = 'db4959d6c0f8c6be10f8e8da1a003fe727acf0c20038fe8f867160cedcda2f68'
ODIN_SHA = '6ddb0ee41350f589c930de8ba268c26d6eb7ab3ba16609889b37de2b0af05191'
KERNEL_SHA = '5daebb16ce2c79d2138bd0c17e60f60c1ee84653a7b17c4d520ca8ce6a6eb8ec'
CONFIG_SHA = 'e382dd2b8bd0dc9bca801d554ebb0c6174d0e44fd4d1e30606be18862dcabe4c'
INITTAB_SHA = 'bb9ce46a1388192b3dfd5eb8af5bf464d1283b03853953e236c348698b01ff99'
# Published once by prepare_delivery.py --smp beside the durable candidate.
IMAGE_SHA = '60a34b2b33ffb6e311d5d5b9c8f4159342a4fe3a1cf45977afb27dd302c31d0a'
RETAINED = Path('workspace/private/outputs/s22plus-smp-v1-20261203/candidate')

ROOT = profile.ROOT
MAINLINE = base_v1.MAINLINE
REVALIDATION = base_v1.REVALIDATION
SMP_SOURCES = (
    POLICY, base_v1.POLICY,
    MAINLINE + 's22plus_canary_h0/smp_observation.h',
    MAINLINE + 's22plus_canary_h0/smp_render.py',
    MAINLINE + 's22plus_canary_h0/smp_wire.py',
    MAINLINE + 's22plus_canary_h0/verify.py',
    MAINLINE + 's22plus_canary_h0/download_ram.py',
    MAINLINE + 's22plus_root_handoff_h0/smp_kernel.py',
    MAINLINE + 's22plus_installed_network_h0/vm_compare.py',
    REVALIDATION + 's22plus_mainline_smp_v1.py',
    REVALIDATION + 's22plus_mainline_smp_v1_review_record.py',
    REVALIDATION + 's22plus_mainline_session_v1.py',
    REVALIDATION + 's22plus_mainline_download_access_v1.py',
    REVALIDATION + 's22plus_mainline_ufs_access_v1.py',
)
SOURCES = tuple(sorted({
    *base_v1.SOURCES,
    *(str(path.relative_to(ROOT)) for path in source_paths(
        ROOT, image={'schema': profile.SMP_SCHEMA}, recovery=True)),
    *SMP_SOURCES,
}))


def source_pins(root):
    return [dict(pin(root / path), path=path) for path in SOURCES]


def retained_bundle(candidate, *, verify_delivery=False):
    """Bind the durable copy to the unchanged offline qualification of the SMP build."""
    depth = len(RETAINED.parts)
    require(candidate.is_absolute() and len(candidate.parents) >= depth,
            'SMP requires the durable retained candidate')
    retained_root = candidate.parents[depth - 1]
    require(private_path(retained_root, candidate) == retained_root / RETAINED,
            'SMP requires the durable retained candidate')
    paths = {'static': ('qualified-static.json', STATIC_SHA),
             'package': ('package/result.json', PACKAGE_SHA),
             'odin': ('odin-candidate/verified.json', ODIN_SHA)}
    receipts = {name: pin(candidate / path) for name, (path, _) in paths.items()}
    require(all(receipts[name]['sha256'] == sha for name, (_, sha) in paths.items()),
            'retained SMP qualification changed')
    static = read(verify(receipts['static']))
    package = read(verify(receipts['package']))
    original_ap = package['copies'][0]['ap']
    require(static['schema'] == MANIFEST_SCHEMA + '-static'
            and static['status'] == 'H0_STATIC_BUNDLE_CHECKED'
            and package['status'] == 'H0_BOOT_V4_PACKAGED_NOT_DEVICE_ADMITTED'
            and static['device_actions'] == package['device_actions'] == 0
            and static['activation'] is package['activation'] is False
            and original_ap['sha256'] == AP_SHA
            and all(row['ap']['sha256'] == AP_SHA and row['boot']['sha256'] == BOOT_SHA
                    for row in package['copies']), 'SMP AP or boot image differs')
    # Receipts keep their build paths for provenance; reads use the durable copy.
    original = Path(static['manifest']['path']).parents[1]

    def copied_path(path):
        return candidate / Path(path).relative_to(original)

    def copied(receipt):
        return dict(receipt, path=str(copied_path(receipt['path'])))

    ap = copied(original_ap)
    manifest = read(verify(copied(static['manifest'])))
    loader = read(verify(copied(static['loader'])))
    require(manifest['schema'] == MANIFEST_SCHEMA and manifest['vm'] is False
            and manifest['physical_admitted'] is False and manifest['device_actions'] == 0
            and manifest['debian_ram']['schema'] == profile.codec.SMP_SCHEMA
            and manifest['debian_ram']['inittab_sha256'] == INITTAB_SHA
            and package['loader_sha256'] == loader['loader']['sha256']
            and loader['kernel']['sha256'] == KERNEL_SHA and loader['kernel']['config_sha256'] == CONFIG_SHA,
            'SMP runtime differs from its qualification')
    if verify_delivery:
        from s22plus_wifi_odin_preflight_v1 import verify_capture

        for copy in package['copies']:
            for item in (copy['boot'], copy['ap']):
                verify(copied(item), maximum=128 << 20)
        odin = read(verify(receipts['odin']))
        board = read(retained_root / 'workspace/public/src/device-action/profiles/s22plus_fyg8.json')
        require(Path(ap['path']).name == 'AP.tar.md5' and odin['ap'] == original_ap
                and odin['odin'] == board['transport']['odin']
                and odin['status'] == 'ODIN_ACCEPTED_AP_NO_DEVICE' and odin['device_actions'] == 0,
                'SMP Odin evidence is for a different input')
        verify_capture(Path(original_ap['path']), copied(odin['capture']))

    for name in ('init', 'observer', 'initramfs'):
        manifest[name] = copied(manifest[name])
    manifest['key_path'] = str(copied_path(manifest['key_path']))
    manifest['inputs'] = [
        copied(item) if Path(item['path']).is_relative_to(original) else item
        for item in manifest['inputs']
    ]
    module = 'usr/lib/g0q_ml030.ko'
    manifest['handoff_members'][module] = copied(manifest['handoff_members'][module])
    manifest['dtb'] = dict(manifest['dtb'], path=str(candidate / 'loader/source/blob/dtb'))
    loader['loader'] = copied(loader['loader'])
    loader['kernel']['image'] = str(candidate / 'loader/source/blob/Image')
    return retained_root, receipts, ap, manifest, loader


member_receipt = base_v1.member_receipt


def image_record(candidate, qualification, qualified, manifest, loader):
    record = base_v1.image_record(candidate, qualification, qualified, manifest, loader)
    require(record['runtime_sources']['kernel']['sha256'] == KERNEL_SHA, 'SMP Image differs')
    return dict(record, schema=profile.SMP_SCHEMA)


def binding(image, *, artifact_bytes=False):
    qualification = image['qualification']
    path = private_path(profile.ROOT, qualification['path'])
    admitted = pin(path.with_name('image-final.json'))
    require(IMAGE_SHA is not None and path.name == 'qualified-final.json' and admitted['sha256'] == IMAGE_SHA
            and read(verify(admitted)) == image, 'unpublished SMP image')
    qualified = read(verify(qualification))
    candidate = Path(qualified['retained']['static']['path']).parent
    _, receipts, ap, manifest, loader = retained_bundle(candidate)
    require(qualified['schema'] == QUALIFICATION and qualified['status'] == 'QUALIFIED_H0_ONLY'
            and qualified['device_actions'] == 0 and qualified['retained'] == receipts
            and qualified['ap'] == ap and image == image_record(candidate, qualification, qualified, manifest, loader),
            'unregistered SMP candidate')
    for item in image['lan_files'].values():
        verify(item, maximum=16 << 20)
    if artifact_bytes:
        require(member_receipt(ap) == image['member'], 'SMP AP member differs')
    return dict(manifest, debian_ram=dict(schema=profile.codec.SMP_SCHEMA, observer=manifest['observer'],
                inittab_sha256=INITTAB_SHA),
                lan_plan=image['lan_plan'], lan_files=image['lan_files'],
                report_version=22, witness_floor_ms=60000, usb_route=True)


def validate(root, task):
    require(root == profile.ROOT, 'SMP owner checkout differs')
    binding(task['N'], artifact_bytes=True)


NEGATIVE = ('PARTIAL_MASK', 'CHANGED_MASK')
NEGATIVE_STATUSES = tuple('SMP_' + result for result in NEGATIVE)


def classify(root, operation, terminal):
    """STABLE_EIGHT plus the full base-v1 pass is 'proved'. A sealed partial or
    changed pair with a checked pre-permit stop and recovery is
    'expected-negative'. Everything else raises."""
    from s22plus_mainline_ufs_access_v1 import rederive_return, rederive_smp
    from s22plus_native_adapter_v3 import Adapter

    directory = Path(operation['task']['path']).parent / 'operation-0001'
    require(canonical(read(directory / 'operation.json')) == canonical(operation), 'different SMP operation')
    require(profile.goal_topic(operation['N']) == profile.SMP_TOPIC, 'previous journal is unresolved')
    historical = terminal['mainline']
    if historical['status'] in NEGATIVE_STATUSES:
        from s22plus_mainline_goal_v1 import checked_closure

        closure = directory.parent / 'closed.json'
        require(closure.is_file(), 'previous journal is unresolved')
        _, checked_operation, checked = checked_closure(root, pin(closure))
        facts = dict(checked['mainline'])
        # Attribution is an in-memory projection. Accept the sealed terminal
        # or the same terminal with the checked dispatch attribution.
        facts.pop('recovery_attribution', None)
        require(canonical(checked_operation) == canonical(operation)
                and checked['mainline']['status'] in NEGATIVE_STATUSES
                and canonical(terminal) in (canonical(checked), canonical(dict(checked, mainline=facts))),
                'unresolved SMP negative; inspect the closed owner')
        return 'expected-negative'

    adapter = Adapter(root, directory)
    smp = rederive_smp(adapter, operation)
    cpu = smp['cpu']
    require(historical.get('smp_cpu') == smp and historical.get('smp_cpu_result') == cpu['cpu_result'],
            'SMP terminal differs from its CPU captures')
    require(cpu['stable_eight'], 'unresolved SMP observation; inspect the closed owner')
    returned = rederive_return(adapter, operation)
    link = returned['link']
    proof = link['result']
    require(proof['smp'] == smp and historical.get('ufs_evidence') == link
            and historical.get('installed_pid1') is proof['installed_pid1']
            and historical.get('installed_wifi_gateway') is proof['wifi_ok']
            and historical.get('installed_usb_ssh') is proof['usb_ssh']
            and historical.get('installed_lan_ssh') is proof['lan_ssh']
            and historical.get('ufs_gate_write_free') is proof['write_free'],
            'SMP terminal differs from its captures')
    require(proof['verdict'] == 'INSTALLED_BASE_V1_OBSERVED'
            and all(proof[name] is True for name in ('installed_pid1', 'wifi_ok', 'usb_ssh', 'lan_ssh', 'write_free'))
            and historical['status'] == 'PASS_KERNEL_SMP_V1'
            and historical.get('automatic_download_return_proved') is True
            and historical.get('original_a_return_proved') is True,
            'unresolved SMP observation; inspect the closed owner')
    return 'proved'
