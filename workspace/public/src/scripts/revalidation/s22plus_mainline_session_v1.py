"""Mainline observation using the existing one-shot Session and physical return."""
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_access_v1 as access
import s22plus_mainline_download_access_v1 as download
from s22plus_debian_handoff_session_v1 import Coordinator as PhysicalCoordinator
from s22plus_native_records_v3 import Journal,pin,read,require,verify
from device_action_raw_capture_v1 import RawCaptureError


def normal_steps(request=None):
    from s22plus_native_session_v3 import Step
    return (Step('android-download','download','A'),Step('install-native-first','transfer','N'),
        Step(profile.SELECTION,download.ACTION if request is not None and download.selected(request) else 'mainline-evidence','N'),Step('install-android','transfer','A'),
        Step('android-final','health','A'))


def validate_result(adapter,step,value,request):
    if step.name!=profile.SELECTION:return
    expected=('AUTHENTICATED_DEBIAN_SYSVINIT_RAM_OBSERVATION' if 'debian_ram' in request['N']
              else 'AUTHENTICATED_CANARY_OBSERVATION')
    if profile.scm_board(request['N']):
        expected=profile.SCM_STATUS
    if profile.max77705_board(request['N']):
        expected=profile.MX_STATUS
    if profile.max77705_route_board(request['N']):
        expected=profile.MXR_STATUS
    if profile.max77705_route_timer_board(request['N']):
        expected=profile.MXT_STATUS
    if profile.wifi_board(request['N']):
        expected=profile.STATION_STATUS if profile.station_board(request['N']) else profile.WIFI_STATUS
    if profile.m4_image(request['N']):
        from s22plus_mainline_m4_v1 import release
        expected=release(request['N']).status
    if profile.backup_image(request['N']):
        from s22plus_mainline_backup_v1 import STATUS
        expected=STATUS
    selected=download.selected(request)
    require(step.action==(download.ACTION if selected else 'mainline-evidence') and
            value==(download.rederive(adapter,request) if selected else access.rederive(adapter,request)) and
            value['proof']['status']==expected, 'mainline raw proof differs')
    rows=Journal(adapter.directory/'journal').rows()
    require(sum(row['event']=='effect-intent' and row['data']['step']=='install-native-first' for row in rows)==1 and
            sum(row['event']=='effect-intent' and row['data']['step']==step.name for row in rows)==int(selected),
            'mainline observation does not follow one candidate transfer')


def return_request(adapter,request):
    if download.selected(request):return download.return_request(adapter,request)
    ready=read(adapter.directory/Coordinator.READY_FILE)
    value=access.rederive(adapter,request)
    require(ready['operation']==pin(adapter.directory/'operation.json') and
            ready['observation']==pin(adapter.directory/(profile.SELECTION+'.json')) and
            read(verify(ready['observation']))==value and
            ready['deadline_ns']<=read(verify(request['grant']))['deadline_ns'] and
            0<ready['deadline_ns']-ready['requested_ns']<=600_000_000_000,
            'mainline physical return request differs')
    return ready


def arrival_deadline(adapter,step,request):
    if step.name=='install-android':
        requested=return_request(adapter,request)['deadline_ns']
        if profile.wifi_ten(request['N']):
            from s22plus_mainline_auto_recovery_v1 import wifi_normal_deadline
            return wifi_normal_deadline(adapter,request,requested)
        return requested
    require(step.name=='install-native-first','unselected mainline normal transfer')
    rows=[r['data'] for r in Journal(adapter.directory/'journal').rows() if r['event']=='effect-intent']
    require(len(rows)==1 and rows[0]['step']=='android-download' and rows[0]['action']=='download',
            'mainline candidate lacks its original Android Download intent')
    return rows[0]['detail']['departure_deadline_ns']+60_000_000_000


def terminal(adapter,request,*,recovered):
    result=dict(status='NO_PROOF',mainline_pid1=False,authenticated_usb=False,
                automatic_recovery_proved=False,original_a_return_proved=True,
                native_admitted=False,replay_authorized=False)
    if profile.m4_image(request.get('N', {})):
        result['service_file_state'] = 'UNVERIFIED'
        from s22plus_mainline_m4_v1 import PC_PANEL_OFF, PANEL_OFF_RELEASES, PC_SUPPLY, PC_WATCH, PC_HOUR, PC_THIRTY, PC_TEN, PC_POWER, LOCAL_REBOOT, VERDICT_SERVICES, STAGED_SERVICES, COLD_SERVICES, APT_STAGE8, STAGED_INSTALLS, APT_STAGES, release, delivery
        if release(request['N']) == APT_STAGES:
            from mainline.s22plus_root_handoff_h0 import apt_stages
            try:
                observation = access.rederive(adapter, request)
                result.update(status=observation['proof']['status'], observation=observation,
                              verified_stages=observation['proof']['stages'])
            except (ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
                result['evidence_error'] = str(error)[:256]
                try:
                    _, value = delivery(adapter.root, APT_STAGES)
                    result['verified_stages'] = apt_stages.observe(adapter, request, value,
                        adapter.folder(profile.SELECTION), prefix=True)
                except (ValueError, OSError, KeyError, TypeError, RawCaptureError):
                    result['verified_stages'] = []
            return link_fact(adapter,request,result)
        from s22plus_mainline_m4_v1 import watchdog_family
        if watchdog_family(release(request['N'])):
            # No service file: the watchdog owner's own facts. Recovery facts come from link_fact.
            result.pop('service_file_state')
            try:
                observation = access.rederive(adapter, request)
                proof = observation['proof']
                from s22plus_mainline_m4_v1 import EARLY
                if release(request['N']) in EARLY.values():
                    require(proof['status']==release(request['N']).status and proof['virtual'] is False,
                            'not physical station evidence')
                    result.update(status=proof['status'],mainline_pid1=True,authenticated_usb=True,
                                  observation=observation,station_send_accepted=proof['send_accepted'],
                                  station_host_received=bool(proof['packet_received']))
                    return link_fact(adapter,request,result)
                result.update(status=proof['status'], mainline_pid1=True, authenticated_usb=True, observation=observation,
                              watchdog_variant=proof['variant'], watchdog_permitted_boot=proof['permitted_boot'],
                              watchdog_permits_consumed=proof['experiment_permits'],
                              watchdog_reentry_refused=proof.get('reentry_refused'))
            except (ImportError, SyntaxError, ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
                result['evidence_error'] = str(error)[:256]
            return link_fact(adapter, request, result)
        try:
            observation = access.rederive(adapter, request)
            from s22plus_mainline_m4_v1 import APT_RELEASES, COLD, LAN_RELEASES, release
            version = release(request['N'])
            if version == PC_WATCH:
                proof=observation['proof']
                result.update(status=proof['status'],observation=observation,
                              rehearsal_park_observed=proof['status']==PC_WATCH.status,
                              clean_release_observed=proof['clean_release_observed'])
            elif version in COLD_SERVICES:
                proof=observation['proof']
                result.update(status=proof['status'],service_file_state='VERIFIED_ON_COLD_SERVICE_BOOT',
                              mainline_pid1=True,installed_lan_http=True,http_status=proof['http']['http_status'],
                              write_commands=proof['write_commands'],write_blocks=proof['write_blocks'],observation=observation)
                if version == PC_SUPPLY:
                    result.update(dispcc_status=proof['status'], observed_service_samples=proof['samples'])
                if version in PANEL_OFF_RELEASES:
                    result.update(panel_off_status=proof['status'], observed_service_samples=proof['samples'])
                if version == PC_HOUR:
                    result.update(installed_ssh=True, observed_service_samples=proof['samples'],
                                  hour_observed=proof['status']==PC_HOUR.status)
                    if result['hour_observed']:
                        from mainline.s22plus_root_handoff_h0.pc_service_hold import service_temperature_trend
                        result['battery_trend']=service_temperature_trend(proof['samples'],60)
                if version == PC_THIRTY:
                    result.update(installed_ssh=True, observed_service_samples=proof['samples'],
                                  thirty_minutes_observed=proof['status']==PC_THIRTY.status)
                    if result['thirty_minutes_observed']:
                        from mainline.s22plus_root_handoff_h0.pc_service_hold import thirty_minute_trend
                        result['battery_trend']=thirty_minute_trend(proof['samples'])
                if version == PC_TEN:
                    result.update(installed_ssh=True, observed_service_samples=proof['samples'],
                                  ten_minutes_observed=proof['status']==PC_TEN.status)
                    if result['ten_minutes_observed']:
                        from mainline.s22plus_root_handoff_h0.pc_service_hold import ten_minute_trend
                        result['battery_trend']=ten_minute_trend(proof['samples'])
                if version == PC_POWER:
                    result.update(installed_ssh=True, observed_service_samples=proof['samples'],
                                  three_minutes_observed=proof['status']==PC_POWER.status)
                if version == LOCAL_REBOOT:
                    result.update(service_file_state='VERIFIED_ON_BOTH_LOCAL_BOOTS',installed_ssh=True,
                                  observed_service_boots=proof['boots'])
                if version in STAGED_SERVICES:
                    result['verified_stages']=proof['verified_stages']
                return link_fact(adapter,request,result)
            if version in APT_RELEASES:
                result.update(status=observation['proof']['status'],service_file_state='VERIFIED_ON_BOTH_BOOTS',
                              mainline_pid1=True,authenticated_usb=False,installed_apt=True,installed_lan_http=True,
                              http_status=observation['proof']['http']['http_status'],observation=observation)
                return link_fact(adapter,request,result)
            state = 'READ_BACK_ON_LATER_COLD_BOOT' if version in (COLD, *LAN_RELEASES) else 'RETAINED_ACROSS_REBOOT'
            result.update(status=observation['proof']['status'], service_file_state=state,
                          mainline_pid1=True, authenticated_usb=version not in LAN_RELEASES, observation=observation)
            if version in LAN_RELEASES:
                result.update(installed_lan_ssh=True, local_service_before_network=True)
        except (ImportError, SyntaxError, ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
            result['evidence_error'] = str(error)[:256]
            version=release(request['N'])
            if version in (*STAGED_INSTALLS, *COLD_SERVICES):
                from mainline.s22plus_root_handoff_h0 import apt_release_owner
                try:
                    _, value = delivery(adapter.root, version)
                    failure={}
                    result['verified_stages'] = apt_release_owner.rederive(adapter,request,value,
                        adapter.folder(profile.SELECTION),staged=True,prefix=True,
                        stage8_terminal=version==APT_STAGE8,failure=failure,
                        cold=apt_release_owner.cold_binding(value) if version in COLD_SERVICES else None)
                    if failure:
                        result['tree_failure' if version in VERDICT_SERVICES else 'stage8_failure']=failure
                except (ValueError,OSError,KeyError,TypeError):
                    result['verified_stages'] = []
        return link_fact(adapter, request, result)
    if profile.backup_image(request.get('N', {})):
        try:
            from s22plus_mainline_backup_v1 import terminal as backup_terminal
            result.update(backup_terminal(adapter,request))
        except (ImportError, SyntaxError, ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
            result['evidence_error']=str(error)[:256]
        return link_fact(adapter,request,result)
    if profile.scm_board(request.get('N', {})):
        result['scm_binding']=None
        # A is already healthy here. Missing candidate machinery can only
        # make its observation unavailable; it must not prevent A recovery.
        try:
            value=access.rederive(adapter,request)
            from s22plus_mainline_scm_v1 import outcome
            result.update(outcome(value['proof']), mainline_pid1=True, authenticated_usb=True,
                          observation=value, physical_return_requested=not recovered)
        except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
            result['evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
        return result
    if profile.max77705_board(request.get('N', {})):
        result['max77705_verdict']=None
        # A is already healthy here. Missing candidate machinery or a missing
        # cue closure only makes the observation unavailable.
        try:
            value=access.rederive(adapter,request)
            from s22plus_mainline_max77705_v1 import outcome
            result.update(outcome(value['proof']), mainline_pid1=True, authenticated_usb=True,
                          observation=value, attach_closure=value['attach'], physical_return_requested=not recovered)
        except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
            result['evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
        return result
    if profile.max77705_route_board(request.get('N', {})):
        result['max77705_route_verdict']=None
        # As above. A pass also needs the host side: the closure shows whether
        # the fallback replug cue was issued before the sealed response.
        try:
            value=access.rederive(adapter,request)
            closure=read(verify(value['attach']))
            from s22plus_mainline_max77705_route_v1 import outcome
            result.update(outcome(value['proof'], cue_issued=closure['cue'] is not None), mainline_pid1=True,
                          authenticated_usb=True, observation=value, attach_closure=value['attach'],
                          physical_return_requested=not recovered)
        except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
            result['evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
        return result
    if profile.station_board(request.get('N', {})):
        try:
            value = access.rederive(adapter, request)
            result.update(status=value['proof']['outcome'], station=value['proof'], authenticated_usb=True,
                          observation=value)
        except (ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
            result['evidence_error'] = dict(type=type(error).__name__, message=str(error)[:256])
        return link_fact(adapter, request, result)
    if profile.wifi_board(request.get('N', {})):
        result['wifi_enumeration'] = 'unobserved'
        try:
            value = access.rederive(adapter, request)
            outcome = value['proof']['enumeration']
            label = {'both_headers': 'OBSERVED_WIFI_PCI_HEADERS', 'root_only': 'OBSERVED_WIFI_PCI_ROOT_ONLY',
                     'no_confirmed_pair': 'WIFI_PCI_ENUMERATION_INCONCLUSIVE'}[outcome]
            result.update(status=label, wifi_enumeration=outcome, authenticated_usb=True, observation=value)
        except (ValueError, OSError, KeyError, TypeError, RawCaptureError) as error:
            result['evidence_error'] = dict(type=type(error).__name__, message=str(error)[:256])
        return link_fact(adapter, request, result)
    if profile.max77705_route_timer_board(request.get('N', {})):
        result['max77705_route_verdict']=None
        # A is already healthy here. A missing or rejected record leaves the
        # observation unavailable; the timed-return facts are added either way.
        try:
            value=access.rederive(adapter,request)
            from s22plus_mainline_max77705_route_timer_v1 import outcome
            result.update(outcome(value['proof']), mainline_pid1=True, authenticated_usb=True,
                          observation=value, physical_return_requested=False)
        except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
            result['evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
        return link_fact(adapter,request,result)
    try:
        value=download.rederive(adapter,request) if download.selected(request) else access.rederive(adapter,request)
        status='PASS_DEBIAN_SYSVINIT_RAM_PID1' if 'debian_ram' in request['N'] else 'PASS_MAINLINE_RAM_USB'
        if 'ssh' in value:status='PASS_DEBIAN_SSH_RAM'
        result.update(status=status,mainline_pid1=True,authenticated_usb=True,
                      observation=value,physical_return_requested=not recovered and not download.selected(request))
        if download.selected(request):
            # A health-only continuation may complete this original normal A;
            # a physical recover-android transfer cannot substitute for it.
            from s22plus_native_session_v3 import Step
            ready=download.return_request(adapter,request)
            returned=adapter.recover_transfer_result(Step('install-android','transfer','A'),request)
            launch=read(verify(returned['launch']))
            end=ready['deadline_ns']
            if profile.wifi_ten(request['N']):
                from s22plus_mainline_auto_recovery_v1 import wifi_normal_deadline
                epoch=read(verify(request['grant']))['host_boot']
                end=wifi_normal_deadline(adapter,request,end,ticket=launch['ticket'],epoch=epoch)
            require(launch['arrival_deadline_ns']==end and
                    ready['requested_ns']<launch['boottime_ns']<end and
                    launch['ticket'] and launch['revalidation'] and returned['completed'] is True,
                    'normal Download/A does not join its original control intent')
            cycle=value['proof'].get('runtime_schema')==profile.codec.CYCLE_SCHEMA
            if cycle:require(value['accepted']['status']=='AUTHENTICATED_RC6_SSH_STOP' and
                    value['ssh']['boot_id']==value['accepted']['boot_id']==value['proof']['boot_id'],
                    'service cycle/SSH evidence absent from normal return')
            result.update(status='PASS_DEBIAN_RC_SSH_CYCLE_RAM' if cycle else 'PASS_MAINLINE_DOWNLOAD_RAM',automatic_download_return_proved=True,
                          original_A_return=returned,download_return=pin(adapter.directory/Coordinator.READY_FILE))
    except (ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
        result['evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
        if download.selected(request):result.update(status='NO_PROOF',automatic_download_return_proved=False)
        # Preserve independent base proof when the later SSH unit fails; no
        # connected action is performed by either rederivation path.
        try:
            if download.selected(request):
                base=download.rederive_base(adapter,request)
                result.update(status='NO_PROOF',mainline_pid1=True,authenticated_usb=True,
                              observation=base,automatic_download_return_proved=False)
                if base['proof'].get('runtime_schema')==profile.codec.CYCLE_SCHEMA:
                    manifest=profile.image_binding(request['N'])
                    closure=download.attach.rederive(adapter.directory,base['window'])
                    ssh=download.ssh_receipt(adapter,request,base,manifest,closure)
                    result.update(observation=dict(base,ssh=ssh['proof'],ssh_capture=ssh['capture']),ssh_proved=True)
                return link_fact(adapter,request,result)
            qualification=read(verify(request['N']['debian_ram']))
            if 'ssh' in qualification:
                base=access.rederive_base(adapter,request)
                if base['proof'].get('runtime_schema')==profile.codec.SSH_SCHEMA:
                    result.update(mainline_pid1=True,authenticated_usb=True,observation=base,ssh_proved=False)
        except (ValueError,OSError,KeyError,TypeError,RawCaptureError):pass
    return link_fact(adapter,request,result)


def automatic_a(adapter,observed):
    """True only when the sole A launch is the automatic owner's: its launch
    names the automatic window receipt, which no attended path records."""
    if observed['status']!='EXACT_DOWNLOAD_OBSERVED':return False
    window=read(verify(observed['window']))
    rows=[r for r in Journal(adapter.directory/'journal').rows() if r['event']=='effect-intent' and
          r['data']['action']=='transfer' and r['data']['role']=='A']
    if len(rows)!=1:return False
    launch=read(verify(rows[0]['data']['detail']['launch']))
    return (launch['step']==rows[0]['data']['step']=='recover-android' and
            launch.get('recovery_window')==observed['window'] and
            launch['arrival_deadline_ns']==window['deadline_ns'] and
            window['opened_ns']<launch['boottime_ns']<window['deadline_ns'])


def link_fact(adapter,request,result):
    ufs = request.get('N',{}).get('ufs_link') is True
    if not ufs and not profile.timed_return(request.get('N', {})):
        return result
    # Recovery is separate from link success. A missing/ambiguous experiment
    # result cannot erase an automatic arrival observation or upgrade it to
    # blanket hang recovery. The transfer/health proof is supplied by Session.
    path=adapter.directory/'io-mainline-auto-recovery'/'observation.json'
    if path.exists():
        try:
            from s22plus_mainline_auto_recovery_v1 import deadline
            # Historical: a later host boot must not erase a sealed observation.
            observed=read(path);deadline(adapter,request,observed['window'],historical=True)
            result.update(automatic_recovery_attempted=True,automatic_recovery_observation=pin(path),
                automatic_download_arrival_observed=observed['status']=='EXACT_DOWNLOAD_OBSERVED',
                automatic_recovery_trigger_proved=False)
            # (Route-timer only: sealed ML050 terminals keep their original fields.)
            if profile.max77705_route_timer_board(request.get('N', {})) or profile.backup_image(request.get('N', {})) or profile.m4_image(request.get('N', {})):
                result['automatic_original_a_dispatched']=automatic_a(adapter,observed)
        except (ValueError,OSError,KeyError,TypeError):pass
    if not ufs:return result
    pilot=profile.pid1_exchange(request['N'])
    if pilot:
        result.update(status='NO_PROOF',installed_pid1=False)
    try:
        from s22plus_mainline_ufs_access_v1 import rederive_witness, rederive_link
        witness=rederive_witness(adapter,request)
        from s22plus_mainline_ufs_image_v1 import witness_floor_for
        floor=witness_floor_for(request['N'])
        # A 60 s floor witness is a same-boot witness, never a five-minute one.
        result.update(mainline_pid1=True,authenticated_usb=True,ufs_witness=witness)
        result.update(dict(same_boot_witness=True,witness_floor_ms=60000) if floor else
                      dict(five_minute_same_boot=True))
    except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
        result['ufs_witness_error']=dict(type=type(error).__name__,message=str(error)[:256])
        return result
    if profile.smp_witness(request['N']):
        # CPU, frequency and thermal outcomes stay separate from the installed-root result.
        try:
            from s22plus_mainline_ufs_access_v1 import rederive_smp, rederive_smp_close
            smp=rederive_smp(adapter,request)
            result.update(smp_cpu=smp,smp_cpu_result=smp['cpu']['cpu_result'])
            if not smp['cpu']['stable_eight']:
                closed=rederive_smp_close(adapter,request)
                result.update(status='SMP_'+smp['cpu']['cpu_result'],smp_pre_permit_close=closed['close'])
                return result
        except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
            result['smp_cpu_error']=dict(type=type(error).__name__,message=str(error)[:256])
            return result
    try:
        link=rederive_link(adapter,request)
        if pilot:
            installed=link['result']['installed_pid1']
            result.update(status='PASS_MAINLINE_INSTALLED_PID1' if installed else 'NO_PROOF',
                          installed_pid1=installed,ufs_link_completed=link['result']['storage']=='UFS_LINK_COMPLETED',
                          ufs_evidence=link)
            if profile.service_exchange(request['N']):
                proof=link['result']['wifi_ten' if profile.wifi_ten(request['N']) else 'm3' if profile.m3_v1(request['N']) else 'm2']
                if (proof['verdict'] == 'SAFETY_FAILURE_ADMITTED_WRITES' or
                        result.get('automatic_download_return_proved') and result.get('original_a_return_proved')):
                    result.update(status=proof['verdict'])
                else:
                    result.update(status='NO_PROOF')
            elif profile.integrated_network(request['N']):
                facts=link['result']
                result.update(installed_wifi_gateway=facts['wifi_ok'],installed_lan_ssh=facts['lan_ssh'],
                              status='PASS_INSTALLED_LAN_SSH' if facts['lan_ssh'] else
                                     'PASS_INSTALLED_WIFI' if facts['wifi_ok'] else 'NO_PROOF')
            elif profile.base1_exchange(request['N']):
                facts=link['result']
                complete=(facts['verdict']=='INSTALLED_BASE_V1_OBSERVED'
                          and result.get('automatic_download_return_proved') is True
                          and result.get('original_a_return_proved') is True)
                passed='PASS_KERNEL_SMP_V1' if profile.smp_v1(request['N']) else 'PASS_INSTALLED_BASE_V1'
                result.update(installed_wifi_gateway=facts['wifi_ok'],installed_usb_ssh=facts['usb_ssh'],
                              installed_lan_ssh=facts['lan_ssh'],ufs_gate_write_free=facts['write_free'],
                              status=passed if complete else 'NO_PROOF')
            return result
        complete=link['result']['status']=='UFS_LINK_COMPLETED'
        result.update(ufs_link_completed=complete,ufs_evidence=link)
        if complete:
            result['status']='PASS_MAINLINE_UFS_LINK'
        elif link['result'].get('return_reason') == 'PRE_EFFECT_REJECTION':
            result.update(status='NO_PROOF',ufs_pre_effect_rejection=True)
        else:
            result['status']='NO_PROOF'
    except (ImportError,SyntaxError,ValueError,OSError,KeyError,TypeError,RawCaptureError) as error:
        result['ufs_evidence_error']=dict(type=type(error).__name__,message=str(error)[:256])
    return result


class Coordinator(PhysicalCoordinator):
    READY_FILE='mainline-return-ready.json'
    SUBJECT_FIELD='observation'
    SUBJECT_STEP=profile.SELECTION

    def steps(self):return normal_steps(self.session.request)

    def prepare_automatic_return(self):
        if not download.selected(self.session.request):return False
        download.return_request(self.session.adapter,self.session.request,create=True)
        return True

    def await_return(self):
        if not profile.timed_return(self.session.request.get('N', {})):
            return super().await_return()
        from s22plus_mainline_auto_recovery_v1 import attempt
        result = attempt(self.session)
        require(result is not None, 'timed Download not observed in the original window')
        return result

    def stopped(self,error):
        pending=super().stopped(error)
        if pending.get('state')!='AWAITING_ATTENDED_RECOVERY':return pending
        if profile.timed_return(self.session.request.get('N', {})) and (self.session.directory/'io-mainline-auto-recovery').exists():
            # A normal-observation return already spent its sole automatic
            # attempt. The stopped owner retains the existing physical/health route.
            return pending
        try:
            from s22plus_mainline_auto_recovery_v1 import attempt
            recovered=attempt(self.session)
            if recovered is not None:
                return recovered
        except Exception as recovery_error:
            from s22plus_native_session_v3 import ResultPublicationError
            if isinstance(recovery_error,ResultPublicationError) or getattr(recovery_error,'protocol_completed',False):
                raise
            self.session.journal.append('automatic-recovery-stopped',error_type=type(recovery_error).__name__,
                error_message=str(recovery_error)[:4096],transfer_failure=getattr(recovery_error,'transfer_failure',None))
        from s22plus_mainline_attach_v1 import cue_settled
        if not cue_settled(self.session.directory):
            pending['next_action'] = 'Resolve the issued attach cue as completed or cancelled before entering Download.'
        return pending

    def require_start(self,attended):
        from s22plus_mainline_task_v1 import session_image
        session=self.session
        if not session_image(session.request['N']):
            return super().require_start(attended)
        # The shared execute path still checks the operation and live claim
        # under the target lease before preflight and at every effect.
        require(attended is False and session.request['operation']=='mainline-ram' and
                session.grant['recovery_mode']=='automatic' and 'session_claim' in session.grant,
                'a SESSION start needs its own automatic grant without an attendance assertion')

    def execute(self,*,attended):
        try:return super().execute(attended=attended)
        finally:
            if (download.selected(self.session.request) or profile.timed_return(self.session.request.get('N', {}))) and any(row['event']=='step-complete' and
                row['data']['step'] in ('install-android','recover-android') for row in self.session.rows()):
                access.cleanup(self.session.adapter,self.session.request)

    def cleanup(self):
        # The inherited stop path must reach physical recovery without waiting
        # for host-network cleanup. Cleanup follows A handling in resume/recover.
        return None

    def resume(self,*,attended,operator_statement=None):
        try:return super().resume(attended=attended,operator_statement=operator_statement)
        finally:access.cleanup(self.session.adapter,self.session.request)
