"""The retained station harness through the last pull, then raw receipt before exit."""

CASES = ("normal", "frozen", "blocked", "reset")


def harness(program):
    return program[:program.index("            result=Virtual(")] + '''            client=Virtual(folder,key,ports,watch,info["duration"],1)
            result=client.observe()
            # The normal VM uses the intact 300 s schedule. For the three
            # 60 s faults only, issue the terminal pull at that shorter end.
            if info["duration"]==60:
                require(client.exchange("U",60),"missing final pull")
            require(len(client.ring.rows)==info["duration"]//30+1 and not client.ring.reset,
                    "missing rows or boot change")
            udp.settimeout(10)
            packet,peer=udp.recvfrom(165)
            require(packet==raw_frame(folder),"different LAN witness")
            try:
                note,peer=udp.recvfrom(117)
            except TimeoutError:
                require(mode=="reset","finish lost")
            else:
                publish(folder/"shutdown.json",dict(raw=note.hex(),source=peer[0],at=probe.clock()))
            require(p.wait(timeout=45)==0,"VM did not return")
            exited=probe.clock()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
    trace=folder/"trace.jsonl"
    if info["duration"]==300:
        replay=classify.Replay([json.loads(line) for line in trace.read_bytes().splitlines()],1,
                               permit_seconds=100,key=key)
        replay.protocol=bv21.Service
        report=replay.assess(300)
        require(report["end"]==300 and report["samples"]==11 and not report["reset"], "schedule")
    publish(folder/"observed.json",dict(exited=exited,station=station,source=pin(src/"build-sk02.json"),
            rows=len(client.ring.rows),console=pin(console),trace=pin(trace),vm=True,authority=False))
'''
