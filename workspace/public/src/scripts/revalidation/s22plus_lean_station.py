"""BV21 delivery and LAN binding for the lean runner's optional station observer."""
from pathlib import Path
import uuid

import s22plus_early_station_v1 as station
import s22plus_v2_attended_registry as lan
from s22plus_native_records_v3 import clock, host_boot, pin, private_path, read, require, verify
from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface

# USB startup, outer timer overhead, late bite, second startup, refused
# re-entry, spare time and Download detection. See m4_collect.check_budget.
RETURN_MARGIN = 120 + 225 + 32 + 120 + 825 + 60 + 105


class Station:
    def __init__(self, root, task, folder):
        private_path(root, Path(task['station']['path']))
        value = read(verify(task['station']))
        seconds = value['duration']
        self.server5 = station.server5(value)
        self.degraded = False
        require(value['variant'] == 'BV21' and value['ap'] == task['ap']
                and value['boot']['sha256'] == task['boot_sha256']
                and value['port'] == station.PORT and value['control_port'] == station.LAN_PORT
                and value['network']['serial'] == task['acm_serial'] and value['acm'] is True
                and isinstance(value['study'], str) and value['study'].strip()
                and type(seconds) is int and 0 < seconds <= 72*3600 and seconds % 300 == 0
                and task['return_seconds'] >= seconds + RETURN_MARGIN, 'wrong BV21 delivery or duration')
        for item in (value['lan_identity'], value['wifi_key'], value['binding'],
                     *value['credentials'].values()):
            private_path(root, Path(item['path']))
            verify(item)
        station.tls_context(value)
        ident = str(uuid.uuid4())
        self.access = dict(uuid=ident, name='s22plus-mainline-'+ident,
            nmcli=pin(Path('/usr/bin/nmcli').resolve(strict=True), maximum=32 << 20),
            ip=pin(Path('/usr/sbin/ip').resolve(strict=True), maximum=32 << 20))
        self.value, self.folder = value, folder
        self.link = lan.bv2_link(value)
        self.plan = self.measure(folder/'d0', self.link['plan'], fresh=True)

    def configuration(self, request):
        return dict(mainline_access=self.access)

    def measure(self, folder, plan, *, fresh=False):
        folder.mkdir(mode=0o700, exist_ok=True)
        observation = lan.observe(self.access, folder, plan, self.link['station'], self.link['mac'],
                                  remeasure=fresh)
        return lan.bv2_observed_plan(self.value, observation, folder)

    def preflight(self):
        require(self.measure(self.folder/'preflight', self.plan) == self.plan, 'LAN changed after D0')

    def check(self):
        try:
            require_wifi_interface(self.plan)
        except OSError as exc:
            raise ValueError('BV2 LAN interface disappeared') from exc

    def collect(self, start, deadline, guard):
        def checked():
            guard()
            if not self.server5:
                self.check()
        checked()
        if self.server5:
            # Require the original interface for STA1. After that, check
            # its index only on WLAN reads, independently of USB.
            self.check()
        window = dict(study=self.value['study'], duration=self.value['duration'], host_boot=host_boot(),
                      from_ns=start, end_ns=deadline-105*station.NS, run=self.folder.name)
        bound = dict(window, end_ns=min(start+240*station.NS, window['end_ns']))
        require(clock() < bound['end_ns'], 'station startup expired')
        proof = station.collect_bound(self, {}, dict(self.value, lan_plan=self.plan), self.folder,
                                      checked, bound, window=window)
        report = proof['report']
        # Loss of consent or LAN cannot erase a known hazard and release automatic restore.
        if report['verdict'] == 'THERMAL_STOP':
            if self.server5:
                self.degraded = report.get('degraded', False)
            return 'THERMAL_STOP'
        checked()
        if self.server5:
            self.degraded = report['degraded']
        if report['verdict'] == 'AWAITING_DOWNLOAD':
            self.pending = report['shutdown']
            self.host = window['host_boot']
        return report['verdict']

    def confirm_download(self, endpoint):
        # Only after the same owner's verified restore and Android health.
        # _flash has already checked the new generation, bound lane, ticket
        # and latest snapshot before dispatch. No extra endpoint observation.
        note = self.pending
        intent = pin(self.folder/'restore/intent.json')
        observed = endpoint['boottime_ns']
        require((self.value['study'] == station.ARMED_STUDY or station.server5(self.value))
                and self.host == host_boot()
                and read(verify(intent)) == endpoint
                and type(observed) is int and note['received_ns'] < observed < note['download_before_ns']
                and verify(note['shutdown']) == self.folder/'station/shutdown.json',
                'missing or late direct Download return')
        return dict(note, download_ns=observed, restore_intent=intent)
