# Shared by the operator's unprivileged client and the offline virtual PC.
def request(addr,tag):
    conn=http.client.HTTPConnection(str(addr),18080,timeout=5,source_address=(str(host),0))
    try:
        conn.request('GET','/',headers={'Connection':'close','User-Agent':'ct3-'+tag})
        response=conn.getresponse()
        response.read(65536)
        return response.status
    finally:
        conn.close()


def web(addr,phase):
    status=request(addr,phase+'-'+str(int(time.time())))
    if status!=200:
        print('check='+phase,'value='+str(status),'limit=200',flush=True)
    return status==200


def load(addr):
    # Stay below the proxy rate. Count the application's own rate limiting.
    started=time.monotonic()
    ok=limited=failed=0
    for i in range(1,201):
        begin=time.monotonic()
        if begin-started>=196:
            break
        try:
            code=request(addr,'load-'+str(i))
            if code==200:
                ok+=1
            elif code==429:
                limited+=1
            else:
                failed+=1
        except (OSError,http.client.HTTPException):
            failed+=1
        if failed>=5:
            break
        time.sleep(max(0,begin+.42-time.monotonic()))
    print('check=http_load ok='+str(ok),'limited='+str(limited),'errors='+str(failed),
          'value='+str(ok+limited),'limit=200','elapsed_s=%.2f'%(time.monotonic()-started),flush=True)
    return int(ok+limited!=200)
