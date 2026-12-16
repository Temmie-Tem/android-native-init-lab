            meta.update(station_start='USB1',usb_observer='W3U1-32')
            # The receiver has no USB control role. Lose the one reply
            # or refuse the exact station without changing the guest.
            def radio():
                while proc.poll() is None:
                    try:
                        packet,(ip,port)=udp.recvfrom(2048)
                    except socket.timeout:
                        continue
                    assert ip=='192.168.73.51'
                    if test=='no-receipt':
                        return 'lost'
                    if test=='deny':
                        owner.stop(folder,'VM denial')
                    return owner.switch_request(folder,meta,key,packet,ip,port,udp)
            with ThreadPoolExecutor(max_workers=2) as pool:
                rx=pool.submit(radio)
                pr=pool.submit(probe,proc,folder,case) if case in ('normal','service-stop') else None
                try:
                    status=tls(x,folder,meta,case)
                except (ValueError,OSError,EOFError):
                    if test not in PRE:raise
                    status='denied'
                service=pr.result() if pr else False
                assert proc.wait(timeout=35)==0
                assert rx.result() == {'deny':'deny','no-receipt':'lost','no-observer':None,
                                       'short-lease':None,'trace-loss':None}.get(test,'grant')
