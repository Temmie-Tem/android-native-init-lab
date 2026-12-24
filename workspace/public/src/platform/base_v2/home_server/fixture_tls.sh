# Test fixture inside the disposable C only. No verification overrides.
test "$(date '+%Z %z')" = "KST +0900"
for file in /etc/resolv.conf /etc/apt/preferences.d/90-no-boot; do
    test "$(stat -c %a "$file")" = 644
done
echo STATION_MODES_AND_KST_OK
test "$(dpkg-query -W -f='${Version}' sudo)" = '1.9.16p2-3+deb13u5'
test -z "$(dpkg --verify sudo)"
echo RUNTIME_SUDO_OK
if [[ -e /home/lab/checked ]]; then
    test "$(dpkg-query -W -f='${Status}' tree)" = "install ok installed"
    tree --version >/run/verified-install
    echo RESUMED_WITH_TREE
else
    test -s /etc/ssl/certs/ca-certificates.crt
    probe() {
        openssl s_client -connect mirror.test:443 -servername mirror.test -verify_hostname mirror.test \
            -verify_return_error </dev/null >/run/verify.log 2>&1
    }
    if probe; then exit 21; fi
    grep -Eqi 'unable to get local issuer|certificate verify failed' /run/verify.log
    if apt-get -o Acquire::Retries=0 -o APT::Update::Error-Mode=any update >/run/apt.log 2>&1; then exit 22; fi
    grep -Eqi 'certificate verification failed|certificate verify failed|certificate is NOT trusted' /run/apt.log
    echo TLS_UNTRUSTED_REFUSED
    cat /root/fixture-ca >>/etc/ssl/certs/ca-certificates.crt
    probe
    apt-get -o APT::Update::Error-Mode=any update
    apt-get --no-install-recommends -y install tree
    tree --version >/run/verified-install
    echo TLS_TRUSTED_ACCEPTED
fi
