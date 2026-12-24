"""Passive evidence. Requires a new per-transfer key, no repeats of this AP."""
import hmac
import uuid


def check(ok,name,value,limit):
    if not ok:
        raise ValueError(f'{name} value={value} limit={limit}')


class Witness:
    def __init__(self,key,seconds=3600):
        check(len(key)==32,'key_bytes',len(key),32)
        self.key,self.seconds=key,seconds
        self.boot=self.epoch=self.end=None
        self.rows=[]
        self.failed=False
        self.missing=0

    def receive(self,packet):
        # Ignore unauthenticated traffic. Any authenticated contradiction
        # taints this evidence permanently, even across a guest reset.
        data,mac=packet[:-32],packet[-32:]
        if not hmac.compare_digest(mac,hmac.digest(self.key,data,'sha256')):
            return False
        check(not self.failed,'previous_error',1,0)
        self.failed=True
        fields=data.decode('ascii').split()
        check(len(fields)>=4,'fields_min',len(fields),4)
        kind,boot,seq,epoch=fields[:4]
        seq,epoch=int(seq),int(epoch)
        same=str(uuid.UUID(boot))==boot and (not self.boot or (self.boot,self.epoch)==(boot,epoch))
        check(same,'one_boot_epoch',int(same),1)
        check(self.end is None,'after_finish',1,0)
        check(60000<=epoch<105000,'promotion_ms',epoch,'[60000,105000)')
        self.boot,self.epoch=boot,epoch
        total=self.seconds//30+1
        if kind=='AIR60ROW':
            check(len(fields)==22,'row_fields',len(fields),22)
            next_seq=len(self.rows)+self.missing+1
            check(next_seq<=seq<=total,'row_seq',seq,f'[{next_seq},{total}]')
            self.missing+=seq-next_seq
            elapsed,gauge,raw,bat,cpu=map(int,fields[4:9])
            due=(seq-1)*30000
            check(due<=elapsed<due+5000,'elapsed_ms',elapsed,f'[{due},{due+5000})')
            age=elapsed+epoch-gauge
            check(0<=age<5000,'gauge_ms',age,'[0,5000)')
            check(36*256<=raw<=65535,'soc256',raw,'[9216,65535]')
            check(0<=bat<45000,'battery_mc',bat,'[0,45000)')
            check(0<cpu<65000,'cpu_mc',cpu,'(0,65000)')
            self.rows.append(fields)
        else:
            check(kind=='AIR60END' and len(fields)==8,'finish_fields',len(fields),8)
            check(seq==len(self.rows)+self.missing==total and self.rows,'total_rows',len(self.rows)+self.missing,total)
            now,last,health,kicks=map(int,fields[4:])
            elapsed=now-epoch
            check(self.seconds*1000<=elapsed<self.seconds*1000+20000,
                  'finish_ms',elapsed,f'[{self.seconds*1000},{self.seconds*1000+20000})')
            check(0<=now-last<15000,'ping_ms',now-last,'[0,15000)')
            check(0<=now-health<5000,'health_ms',now-health,'[0,5000)')
            check(health>epoch+int(self.rows[-1][4]),'probe_after_ms',health,epoch+int(self.rows[-1][4]))
            check(kicks>0,'kicks',kicks,'>0')
            self.end=now
        self.failed=False
        return True

    def evidence(self,*,transfer_ns,first_ns,finish_ns,download_ns,ssh_boot):
        """Provisional H0 evidence only, without any authority or restore decision.

        The caller binds this series to a first use of the exact AP/key, a
        single host boot, the authenticated SSH login and the fresh Download
        intent. Never use the final self-report as an Android health result.
        """
        check(self.end is not None and not self.failed,'complete',0,1)
        check(self.missing==0,'missing_rows',self.missing,0)
        check(ssh_boot==self.boot,'SSH_same_boot',int(ssh_boot==self.boot),1)
        check(transfer_ns<first_ns<finish_ns<download_ns,'ordered_times',0,1)
        gap=download_ns-finish_ns
        check(gap<12*10**9,'direct_download_ns_lt',gap,12*10**9)
        # Timing cross-check only. BOOTTIME can advance by a few ms between
        # snapshot and emission. Require a full guest hour independently.
        skew=abs((finish_ns-first_ns)-(self.end-self.epoch-int(self.rows[0][4]))*10**6)
        check(skew<12*10**9,'host_guest_skew_ns_lt',skew,12*10**9)
        linked=sum(row[16:18]==['1','1'] for row in self.rows)
        return dict(rows=len(self.rows),linked=linked,duration_s=self.seconds,
                    continuous_observation=linked==len(self.rows),armed_ms=self.end)
