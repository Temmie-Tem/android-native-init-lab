# Controlled private test inputs only, added to the VM copy at build time.
if [[ $op == install && $1 == s4-fixture ]]; then
    dpkg -i /run/s4/failing.deb
    exit 41
fi
