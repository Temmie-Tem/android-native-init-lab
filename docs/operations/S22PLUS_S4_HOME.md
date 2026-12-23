# S22+ S4 집에서 쓰는 법 · Home guide

## 한국어

S3 설치가 끝나고 S4 실행을 따로 승인한 뒤에 쓰세요. 처음에는 30분 동안 곁에서 지켜보세요.
PC에서 `workspace/public/src/platform/base_v2/diskroot` 폴더로 이동하세요.
기존 서버용 명령과 구별하려고 앞에 `./`를 붙입니다.

1. PC 창 하나에서 `./s22 watch`를 실행하고 계속 열어 두세요. 시간을 맞추고 상태를 저장합니다.
2. 다른 창에서 `./s22`를 실행하세요. 화면에 Debian A 또는 B가 보이면 디스크에 접속한 것입니다.
   처음에는 B입니다. RAM이라고 나오면 디스크 작업을 멈추세요. `./s22 ram`은 복구용입니다.
3. 디스크에서 `apt update`, `apt install nano curl`, `nano --version`, `apt remove nano`를 쓸 수 있습니다.
   사용자는 lab입니다. sudo는 없습니다. 커널과 펌웨어 등 부팅에 관련된 패키지는 막습니다.
   `apt service cron`이나 `apt service nginx`로 설치된 서비스를 시작하세요.
   `apt service stop`으로 멈추세요. 디스크에서는 systemctl로 관리할 수 없습니다.
4. 웹 서버를 열려면 먼저 `exit`로 PC로 돌아오세요. 기본값은 닫힘입니다.
   `./s22 publish lighttpd 80`으로 기본 웹 서버를 여세요.
   nginx를 설치했다면 대신 `./s22 publish nginx 81`을 써도 됩니다.
   서비스 하나만 열 수 있습니다. 포트는 80 또는 81입니다.
   `./s22 ports`에서 주소와 active 값을 확인하세요. 0이면 닫혀 있습니다.
   같은 집 와이파이에서 브라우저로 `http://폰주소:포트/index.lighttpd.html`을 여세요.
   암호 없이 볼 수 있는 일반 HTTP입니다. 비밀 자료를 올리지 마세요.
   공유기의 포트 전달이나 외부 프록시를 쓰지 마세요.
5. PC에서 `./s22 unpublish`로 외부 접속을 닫으세요.
   서버를 바꿀 때는 디스크에서 `apt service stop`도 실행하세요.
   패키지 작업을 하면 서비스가 멈춥니다. 필요하면 같은 공개 명령으로 다시 여세요.
6. 보통은 데비안 패키지만 내려받을 수 있습니다. 다른 사이트가 필요하면 PC에서
   `./s22 web example.org`처럼 사이트 하나를 정하세요. 그 창에서 `curl https://example.org/`를 쓰세요.
   창을 닫으면 허용이 끝납니다. 그동안 디스크의 다른 프로그램도 그 사이트를 쓸 수 있습니다.
   패키지 작업은 `./s22`로 다시 접속해서 하세요.

정상 종료 때 패키지, 홈 파일, 공개 설정이 저장됩니다. 다음 실행 때 공개 설정도 다시 적용됩니다.
`exit`은 접속만 끊습니다. 변경을 버리려면 디스크에서 `apt rollback`을 쓰세요.
실패한 작업 뒤에는 다음 승인된 실행에서 `./s22 resume`으로 이전 정상 상태를 쓰세요.
파일시스템이 손상됐거나 검증에 실패하면 RAM에서 멈추세요. 자동으로 복구하지 않습니다.

## English

After a successful S3 installation and separate S4 approval, attend the first 30-minute trial.
Use the S4 client in `workspace/public/src/platform/base_v2/diskroot`.

1. Keep `./s22 watch` running on the PC for time and exports. In another terminal use `./s22`.
   Check for Debian A or B, initially B. Stop disk work at a RAM prompt. Use `./s22 ram` for rescue.
2. As lab try `apt update`, `apt install nano curl`, `nano --version` and `apt remove nano`.
   There is no sudo. Boot-related packages are blocked. Use `apt service cron`,
   `apt service nginx` or `apt service stop`. RAM systemd does not manage disk services.
3. Exit the disk shell. At the PC use `./s22 publish lighttpd 80` for the included server,
   or install nginx first and use `./s22 publish nginx 81`. One server at a time, TCP 80 or 81.
   Check `./s22 ports` for the private host and **active** port. Zero means closed.
   Visit `http://PHONE:PORT/index.lighttpd.html` from home Wi-Fi. HTTP is public within this LAN.
   Keep secrets out of the web directory. Disable router forwarding and outside proxies.
4. Use `./s22 unpublish` on the PC to close access. Also stop the disk service before switching
   servers. Package operations stop services. Repeat the same publish command to reopen now.
5. Normal access is for signed Debian packages. For one HTTPS destination, exit and run
   `./s22 web example.org`, then `curl https://example.org/`. For Git use the exact public host
   of an HTTPS clone URL. All disk processes share that temporary route. Exit to end it.
   Reconnect normally for apt. Other hosts, including redirects, need separate sessions.

A clean timed return saves packages, home files and the publication choice, initially off.
A saved rule reopens on the next verified start. Exiting SSH only disconnects.
Use `apt rollback` to discard the trial. After a failed trial use `./s22 resume` on the next
approved boot to work from the last good copy. Recovery leaves HTTP off. Dirty or unverifiable
storage stays in RAM rescue without automatic repairs.
