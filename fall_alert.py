#!/usr/bin/env python3
"""WiFi CSI fall detector for Raspberry Pi (Nexmon CSI) with email alerts via FormSubmit.

Reads Nexmon CSI UDP packets (port 5500) from wlan0, turns them into a motion
metric, and sends an email when a big motion spike is followed by stillness.
Standard library only. Needs root (raw socket).
"""
import argparse
import json
import math
import os
import socket
import struct
import sys
import time
import urllib.request

CSI_PORT = 5500
CSI_HEADER = 18  # magic(2) rssi(1) fctl(1) mac(6) seq(2) core/stream(2) chanspec(2) chip(2)
CSI_MAGIC = 0x1111


def parse_frame(frame, mac_filter=None):
    """Return CSI amplitudes from a raw Ethernet frame, or None if it is not a CSI packet."""
    if len(frame) < 42 or frame[12:14] != b"\x08\x00":
        return None
    ihl = (frame[14] & 0x0F) * 4
    if frame[23] != 17:  # not UDP
        return None
    udp = 14 + ihl
    if struct.unpack_from(">H", frame, udp + 2)[0] != CSI_PORT:
        return None
    payload = frame[udp + 8:]
    if len(payload) < CSI_HEADER + 4 or struct.unpack_from("<H", payload, 0)[0] != CSI_MAGIC:
        return None
    if mac_filter and payload[4:10] != mac_filter:
        return None
    n = (len(payload) - CSI_HEADER) // 4
    # bcm43455c0 (Pi 3B+/4) sends int16 I/Q pairs.
    iq = struct.unpack_from(f"<{2 * n}h", payload, CSI_HEADER)
    return [math.hypot(iq[k], iq[k + 1]) for k in range(0, 2 * n, 2)]


class MotionMeter:
    """Mean change of the normalized amplitude profile between packets, smoothed with an EMA."""

    def __init__(self, alpha=0.3):
        self.alpha = alpha
        self.prev = None
        self.value = 0.0

    def update(self, amps):
        mean = sum(amps) / len(amps)
        if mean <= 0:
            return self.value
        norm = [a / mean for a in amps]  # cancels gain/AGC jumps
        if self.prev is not None and len(self.prev) == len(norm):
            diff = sum(abs(a - b) for a, b in zip(norm, self.prev)) / len(norm)
            self.value = self.alpha * diff + (1 - self.alpha) * self.value
        self.prev = norm
        return self.value


class FallDetector:
    """Fall = motion above `spike`, then motion below `still` for `still_secs` within `max_wait` seconds."""

    def __init__(self, spike, still, still_secs=8.0, max_wait=15.0):
        self.spike, self.still = spike, still
        self.still_secs, self.max_wait = still_secs, max_wait
        self.armed_at = None
        self.still_since = None

    def update(self, metric, t):
        if metric >= self.spike:
            self.armed_at, self.still_since = t, None
            return False
        if self.armed_at is None:
            return False
        if metric < self.still:
            self.still_since = self.still_since or t
            if t - self.still_since >= self.still_secs:
                self.armed_at = self.still_since = None
                return True
        else:
            self.still_since = None
        if t - self.armed_at > self.max_wait:
            self.armed_at = self.still_since = None  # person kept moving: not a fall
        return False


def send_email(to, subject, message):
    """Send via FormSubmit. The first email to a new address is an activation link you must click."""
    req = urllib.request.Request(
        f"https://formsubmit.co/ajax/{to}",
        data=json.dumps({"_subject": subject, "message": message}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--iface", default="wlan0")
    p.add_argument("--mac", help="only use frames from this transmitter (router MAC, aa:bb:cc:dd:ee:ff)")
    p.add_argument("--email", default=os.environ.get("FALL_ALERT_EMAIL"), help="or set FALL_ALERT_EMAIL")
    p.add_argument("--spike", type=float, default=0.5, help="motion level that counts as a fall impact")
    p.add_argument("--still", type=float, default=0.1, help="motion level that counts as lying still")
    p.add_argument("--still-secs", type=float, default=8.0)
    p.add_argument("--cooldown", type=float, default=300.0, help="seconds between emails")
    p.add_argument("--calibrate", action="store_true", help="print motion level once per second, no alerts")
    p.add_argument("--dry-run", action="store_true", help="print alerts instead of emailing")
    a = p.parse_args()

    if not (a.calibrate or a.dry_run or a.email):
        sys.exit("Set --email or FALL_ALERT_EMAIL (or use --dry-run / --calibrate).")
    mac = bytes.fromhex(a.mac.replace(":", "")) if a.mac else None

    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
    sock.bind((a.iface, 0))
    meter = MotionMeter()
    det = FallDetector(a.spike, a.still, a.still_secs)
    last_alert = -a.cooldown
    tick, peak, count = time.monotonic(), 0.0, 0
    print(f"Listening for CSI on {a.iface}:{CSI_PORT}...", flush=True)

    while True:
        amps = parse_frame(sock.recv(65535), mac)
        if amps is None:
            continue
        now = time.monotonic()
        m = meter.update(amps)
        count += 1
        peak = max(peak, m)
        if now - tick >= 1:
            if a.calibrate:
                print(f"packets/s={count:4d}  motion={m:.3f}  peak={peak:.3f}", flush=True)
            elif count < 5:
                print(f"warning: only {count} CSI packets/s, generate traffic (see README)", flush=True)
            tick, peak, count = now, 0.0, 0
        if a.calibrate or not det.update(m, now):
            continue
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{stamp}] FALL DETECTED", flush=True)
        if now - last_alert < a.cooldown:
            continue
        last_alert = now
        if a.dry_run:
            continue
        try:
            send_email(a.email, "Fall alert: possible fall detected",
                       f"Possible fall detected at {stamp}. Please check on them.")
            print("email sent", flush=True)
        except Exception as e:  # keep monitoring even if email fails
            print(f"email failed: {e}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
