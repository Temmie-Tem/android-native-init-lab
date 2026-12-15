#!/network/busybox sh
if /network/busybox grep -q diag=no-ap /diag; then echo wpa_state=SCANNING; exit 0; fi
echo ssid=model
echo wpa_state=COMPLETED
echo key_mgmt=WPA2-PSK
echo bssid=model
