#!/bin/sh
# Configure Nexmon CSI capture on a Raspberry Pi 3B+/4 (Nexmon CSI must already be installed).
# Usage: sudo ./setup_csi.sh <channel>/<bandwidth> <router-mac>
# Example: sudo ./setup_csi.sh 36/80 aa:bb:cc:dd:ee:ff
set -e
[ $# -eq 2 ] || { echo "usage: sudo $0 <channel>/<bandwidth> <router-mac>"; exit 1; }

params=$(makecsiparams -c "$1" -C 1 -N 1 -m "$2")
ifconfig wlan0 up
nexutil -Iwlan0 -s500 -b -l34 -v"$params"
iw dev wlan0 interface add mon0 type monitor 2>/dev/null || true
ip link set mon0 up
echo "CSI capture on. Check with: sudo tcpdump -i wlan0 dst port 5500 -c 5"
