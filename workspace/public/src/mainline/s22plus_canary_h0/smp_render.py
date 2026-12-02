"""Render the SMP-specific proof without modifying the pinned legacy producer."""


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError('SMP observer insertion point differs')
    return source.replace(old, new)


def base(source):
    source = replace(source, 'static int proof(', '''
#undef G0Q_BODY_SIZE
#define G0Q_BODY_SIZE 356U
#undef G0Q_RESPONSE_MAGIC
#define G0Q_RESPONSE_MAGIC "G0QXRS1\\0"
#include "smp_observation.h"

static int proof(''')
    source = replace(source, '    long cpus=sysconf(_SC_NPROCESSORS_ONLN);if(cpus!=1)return EINVAL;',
                     '    uint32_t cpus, mask;\n'
                     '    int cpu_error = smp_online(&cpus, &mask);\n'
                     '    if (cpu_error) return cpu_error;')
    return replace(source, '    g_tag(response+G0Q_BODY_SIZE,',
                   '    g_put32(response+352, mask);\n    g_tag(response+G0Q_BODY_SIZE,')


def late_witness(source):
    return replace(source, '    /* A late witness alone cannot dispatch.',
                   '    if ((err = smp_send_late(fd, base, witness, next))) return err;\n'
                   '    if (g_u32(base + 352) != 0xff || g_u32(next + 352) != 0xff) return ENODATA;\n'
                   '    /* A late witness alone cannot dispatch.')


def bind_return(source):
    """Bind the Download-return digest to both CPU witnesses (handset and VM serve())."""
    return replace(source, '        memcpy(response+40, ml030_result_digest, 32);',
                   '        smp_bind_return(ml030_result_digest);\n'
                   '        memcpy(response+40, ml030_result_digest, 32);')


def late(source):
    return bind_return(late_witness(source))
