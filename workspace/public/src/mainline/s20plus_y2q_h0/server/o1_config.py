"""Timer-only server30 builds. Keep both baseline and experiment config pins."""

PINS = {
    's20-o1a': {
        'board': '80705512ffd2bade90c97ba85968c3147860277855deb4d79aaf0482d1976463',
        'model': '10efbdf527b51e3282be9ed3b202219eb10822950425ace282464e15eff6ae1d',
    },
    's20-o1b': {
        'board': '11c4d628d437582d7a490604dca092e8e25426befcc8696c5704ef0fe16c7eb3',
        'model': '1b1d603e23181d0741ec5d4d11cdac953663aa3c8376ac484c87b18dc5cb200f',
    },
}


def options(name, base):
    if name not in PINS:
        return (), base
    flags = ('-e', 'HIGH_RES_TIMERS')
    if name == 's20-o1b':
        # NO_HZ_IDLE selects MENU. Preserve the baseline LADDER build too.
        flags += ('-d', 'HZ_PERIODIC', '-e', 'NO_HZ_IDLE', '-e', 'CPU_IDLE_GOV_LADDER')
    return flags, PINS[name]
