#!/usr/bin/env python3
"""Minimal scriptable serial console (stdlib only).

Usage:
  serial_console.py [--dev DEV] [--baud N] [--read SECS] [SEND ...]

Each SEND arg is a line written to the port (CRLF appended), with a short
pause between lines. After sending, reads for --read seconds and prints
whatever the device returned. Use SEND of '\\n' for a bare newline, or
'^C' to send Ctrl-C.
"""
import sys, os, termios, tty, fcntl, select, time, argparse

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", default="/dev/cu.usbmodem1101")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--read", type=float, default=3.0)
    ap.add_argument("--gap", type=float, default=0.4)
    ap.add_argument("send", nargs="*")
    a = ap.parse_args()

    std = getattr(termios, f"B{a.baud}", None)
    fd = os.open(a.dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        # ensure receiver enabled + ignore modem control lines
        attrs[2] |= (termios.CLOCAL | termios.CREAD)
        base = std if std is not None else termios.B19200
        attrs[4] = base
        attrs[5] = base
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        if std is None:
            # macOS non-standard baud via IOSSIOSPEED ioctl
            import struct
            IOSSIOSPEED = 0x80045402
            fcntl.ioctl(fd, IOSSIOSPEED, struct.pack("I", a.baud))
        flags = fcntl.fcntl(fd, fcntl.F_GETFL)
        fcntl.fcntl(fd, fcntl.F_SETFL, flags & ~os.O_NONBLOCK)

        for s in a.send:
            if s == "^C":
                payload = b"\x03"
            elif s == r"\n":
                payload = b"\r\n"
            else:
                payload = (s + "\r\n").encode()
            os.write(fd, payload)
            time.sleep(a.gap)

        end = time.time() + a.read
        buf = b""
        while time.time() < end:
            r, _, _ = select.select([fd], [], [], 0.3)
            if r:
                try:
                    chunk = os.read(fd, 4096)
                    if chunk:
                        buf += chunk
                except OSError:
                    pass
        sys.stdout.write(buf.decode(errors="replace"))
        sys.stdout.flush()
    finally:
        os.close(fd)

if __name__ == "__main__":
    main()
