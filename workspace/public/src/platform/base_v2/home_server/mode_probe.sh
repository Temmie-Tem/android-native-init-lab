# Runs through the simulated LAN login, entirely inside QEMU.
set -eu
export LC_ALL=C
for f in /etc/resolv.conf /etc/apt/preferences.d/90-no-boot; do
    got=$(stat -c %a "$f")
    test "$got" = "$expected" || { echo "check=$f value=$got limit=$expected"; exit 1; }
done
for user in _apt lab; do
    sudo -n -u "$user" /bin/sh -ec '
        test "$(id -un)" = "$1"
        dir=$(mktemp -d)
        dns=0; download=0
        getent ahostsv4 deb.debian.org >"$dir/dns" && dns=1
        /usr/lib/apt/apt-helper -o Acquire::ForceIPv4=true -o Acquire::Retries=0 -o Acquire::http::Timeout=4 download-file \
            http://deb.debian.org/tree.deb "$dir/tree.deb" SHA256:"$3" >"$dir/log" 2>&1 && download=1
        echo "MODE_PROBE user=$1 dns=$dns download=$download"
        if test "$2" = 400; then
            test "$dns:$download" = 0:0
            grep -qi "failure resolving" "$dir/log"
            test ! -r /etc/apt/preferences.d/90-no-boot
        else
            test "$dns:$download" = 1:1
            test -r /etc/apt/preferences.d/90-no-boot
            echo "$3  $dir/tree.deb" | sha256sum -c - >/dev/null
        fi
    ' probe "$user" "$expected" "$digest"
done
if test "$expected" = 400; then
    if test "$manual" = 1; then
        sudo -n chmod 0644 /etc/resolv.conf /etc/apt/preferences.d/90-no-boot
        sudo -n -u _apt getent ahostsv4 deb.debian.org >/dev/null
        echo MANUAL_MODES_644
    fi
    test ! -e "$HOME/hello.txt"
    echo retained >"$HOME/hello.txt"
    sudo -n dpkg -i /run/server7/model.deb
else
    test "$(cat "$HOME/hello.txt")" = retained
    test "$(date '+%Z %z')" = "KST +0900"
    for cmd in apt apt-get; do
        test "$(command -v "$cmd")" = "/usr/local/bin/$cmd"
        # Exercise the actual preamble on a tty and a pipe, replacing
        # only the final exec so the test starts no package transaction.
        pre=$(sed '/^exec /,$d' "/usr/local/bin/$cmd")
        pre="$pre"'
echo "$DEBIAN_FRONTEND"'
        test "$(env -u DEBIAN_FRONTEND sh -ec "$pre")" = teletype
        test "$(env -u DEBIAN_FRONTEND sh -ec "$pre" </dev/null)" = noninteractive
        test "$(DEBIAN_FRONTEND=editor sh -ec "$pre")" = editor
    done
    sudo -n env DEBIAN_FRONTEND=teletype perl -MDebconf::AutoSelect -e '
        die unless ref(Debconf::AutoSelect::make_frontend()) eq "Debconf::FrontEnd::Teletype";'
    echo KST_AND_DEBCONF_OK
fi
tree --version >/dev/null
dpkg-query -s tree | grep -q '^Status: install ok installed$'
echo PERSISTED_HOME_AND_TREE
