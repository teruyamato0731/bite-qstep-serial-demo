"""Run the C++ simulated device through a Linux/POSIX pseudoterminal."""
import argparse
import math
import os
import pty
import select
import struct
import subprocess
import time
import tty
from pathlib import Path

from cobs import cobs

SCHEMA = struct.Struct("<BHh")
STEP = 0.125
LIMIT = 800


def quantize(value: float) -> int:
    if not math.isfinite(value) or not -100.0 <= value <= 100.0:
        raise ValueError("temperature outside protocol range")
    scaled = value / STEP
    return math.floor(scaled + 0.5) if scaled >= 0 else math.ceil(scaled - 0.5)


def frame(kind: int, seq: int, code: int) -> bytes:
    return cobs.encode(SCHEMA.pack(kind, seq, code)) + b"\x00"


def write_all(fd, data):
    while data:
        written = os.write(fd, data)
        data = data[written:]


class Receiver:
    def __init__(self, fd):
        self.fd = fd
        self.pending = bytearray()

    def receive(self, timeout=2.0):
        end = time.monotonic() + timeout
        while b"\x00" not in self.pending:
            remaining = end - time.monotonic()
            if remaining <= 0 or not select.select([self.fd], [], [], remaining)[0]:
                raise TimeoutError("no complete response")
            self.pending.extend(os.read(self.fd, 1024))
        packet, _, rest = self.pending.partition(b"\x00")
        self.pending = bytearray(rest)
        return SCHEMA.unpack(cobs.decode(bytes(packet)))


def demo(executable: Path):
    master, slave = pty.openpty()
    tty.setraw(slave)
    proc = subprocess.Popen([str(executable.resolve())], stdin=slave, stdout=slave)
    os.close(slave)
    try:
        rx = Receiver(master)
        # Wrong-length, corrupt COBS, overlong frame, wrong kind and invalid code.
        bad = (b"\x02\x01\x00" + b"\x06\x01\x00" + b"\x01" * 20 + b"\x00"
               + frame(99, 91, 0) + frame(1, 92, 801))
        write_all(master, bad)
        # A request split across separate writes, followed by two concatenated frames.
        samples = [(65535, 100.0), (0, 0.0), (1, 18.37), (2, -12.4)]
        messages = [frame(1, seq, quantize(value)) for seq, value in samples]
        write_all(master, messages[0][:2])
        write_all(master, messages[0][2:] + b"".join(messages[1:]))
        for seq, value in samples:
            sent = quantize(value)
            kind, answered_seq, actual = rx.receive()
            expected = quantize(0.9 * sent * STEP + 0.2)
            assert (kind, answered_seq, actual) == (2, seq, expected)
            print(f"seq={seq:5} requested={value:7.3f} °C code={sent:4} "
                  f"received={actual * STEP:7.3f} °C code={actual:4}")
        # All invalid frames should have produced no response; valid requests got one each.
        assert not rx.pending
        assert not select.select([master], [], [], 0.15)[0]
        print("Malformed frames ignored; four round trips passed.")
    finally:
        proc.terminate()
        proc.wait(timeout=3)
        os.close(master)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", type=Path)
    demo(parser.parse_args().device)
