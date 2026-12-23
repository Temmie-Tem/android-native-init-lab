"""Host checks for the actual merged FDT, timeout callback and both TCP directions."""
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess as sp
import sys

from build_dt import nodes, require, resources, validate


def dt_checks(out, base, stock):
    board, vendor = nodes(base), nodes(stock)
    merged = nodes(out / 'g0q-bwmon.dtb')
    expected = {'cpu': resources(vendor, 'llcc', 4), 'llcc': resources(vendor, 'ddr', 5)}
    validate(board, merged, expected)
    for kind, (_, _, values) in expected.items():
        table = merged['/__symbols__'][kind + '_bwmon_opp_table'][:-1].decode()
        last = merged[table + '/opp-' + str(len(values) - 1)]
        original = last['opp-peak-kBps']
        last['opp-peak-kBps'] = struct.pack('>I', 2**32 - 1)
        try:
            validate(board, merged, expected)
        except ValueError as error:
            require(str(error) == 'OPP mismatch', 'wrong refusal')
        else:
            raise ValueError('accepted excess vote')
        last['opp-peak-kBps'] = original


def timer_check(out):
    # Compile the patched callback verbatim against a fake queue and timer.
    text = (out / 'src/drivers/usb/gadget/function/f_ncm.c').read_text()
    start = text.index('static enum hrtimer_restart ncm_tx_timeout(')
    callback = text[start:text.index('\n}', start) + 2]
    fixture = r"""
#include <stddef.h>
#include <assert.h>
#define READ_ONCE(x) (x)
#define container_of(ptr,type,member) ((type *)((char *)(ptr) - offsetof(type,member)))
#define NETDEV_TX_BUSY 16
#define HRTIMER_MODE_REL_SOFT 5
#define TX_TIMEOUT_NSECS 300000
enum hrtimer_restart { HRTIMER_NORESTART };
struct hrtimer { int calls; };
struct net_device;
struct ops { int (*ndo_start_xmit)(void *, struct net_device *); };
struct net_device { struct ops *netdev_ops; };
struct f_ncm { struct net_device *netdev; struct hrtimer task_timer; };
static int busy, calls;
static int xmit(void *p, struct net_device *n)
{
    assert(!p && n);
    calls++;
    return busy;
}
static void hrtimer_start(struct hrtimer *t, int delay, int mode)
{
    assert(delay == 300000 && mode == HRTIMER_MODE_REL_SOFT);
    t->calls++;
}
""" + callback + r"""
int main(void)
{
    struct ops ops = { xmit };
    struct net_device net = { &ops };
    struct f_ncm f = {0};
    struct hrtimer *t = &f.task_timer;
    assert(ncm_tx_timeout(t) == HRTIMER_NORESTART && !calls && !t->calls);
    f.netdev = &net;
    assert(ncm_tx_timeout(t) == HRTIMER_NORESTART && calls == 1 && !t->calls);
    busy = NETDEV_TX_BUSY;
    assert(ncm_tx_timeout(t) == HRTIMER_NORESTART && calls == 2 && t->calls == 1);
    busy = 0;
    assert(ncm_tx_timeout(t) == HRTIMER_NORESTART && calls == 3 && t->calls == 1);
}
"""
    sp.run(['gcc', '-Wall', '-Werror', '-x', 'c', '-', '-o', out / 'timer'],
           input=fixture, text=True, check=True)
    sp.run([out / 'timer'], check=True)


def stream(bench, send, receive, success):
    addr = socket.inet_ntoa(struct.pack('!I', socket.INADDR_LOOPBACK))
    env = dict(os.environ, BENCH_PEER=addr, BENCH_LOCAL=addr)
    with socket.socket() as sock:
        sock.bind((addr, 0))
        port = str(sock.getsockname()[1])
    with sp.Popen([bench, 'listen', send, '-', '4', port], stdout=sp.PIPE,
                  stderr=sp.PIPE, env=env) as listener:
        try:
            require(listener.stdout.readline() == b'ready\n', 'listener failed')
            client = sp.run([bench, 'connect', receive, '-', '4', port],
                            capture_output=True, timeout=5, env=env)
            output, _ = listener.communicate(timeout=5)
            if success:
                require(client.returncode == listener.returncode == 0, 'TCP failure')
                result = output + client.stdout
                for item in [b'send-acked bytes=4194304', b'receive bytes=4194304', b'retrans=']:
                    require(result.count(item) == 1, 'TCP accounting')
            else:
                require(client.returncode and listener.returncode and not output
                        and not client.stdout, 'mismatched endpoints accepted')
        finally:
            if listener.poll() is None:
                listener.kill()


def main(out, base, stock):
    os.environ['TMPDIR'] = str(out.resolve())
    dt_checks(out, base, stock)
    timer_check(out)
    bench = out / 'bench-host'
    cpu = str(min(os.sched_getaffinity(0)))
    mem = sp.check_output([bench, 'mem', cpu, '8'], timeout=5)
    require(mem.count(b'bytes=8388608') == 6 and mem.count(b'read-verify') == 2, 'memory')
    if shutil.which('qemu-aarch64'):
        arm = sp.check_output(['qemu-aarch64', out / 'bench', 'mem', '-', '8'], timeout=10)
        require(arm.count(b'bytes=8388608') == 6 and arm.count(b'read-verify') == 2, 'ARM memory')
        print('PASS: ARM64 user-mode memory smoke test')
    for args in [['mem', '-', '513'], ['mem', '-', '0'], ['listen', 'tx', '-', '1', '5201']]:
        require(sp.run([bench, *args], env={}, capture_output=True, timeout=2).returncode == 1,
                'input accepted')
    stream(bench, 'tx', 'rx', True)
    stream(bench, 'rx', 'tx', True)
    stream(bench, 'tx', 'tx', False)
    print('PASS: excess votes rejected, timer branches, memory, loopback both ways, negative cases')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
