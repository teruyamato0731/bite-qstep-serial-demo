# bite-qstep-serial-demo

[![CI](https://github.com/teruyamato0731/bite-qstep-serial-demo/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/teruyamato0731/bite-qstep-serial-demo/actions/workflows/ci.yml) [![MIT](https://img.shields.io/badge/license-MIT-67ac09.svg)](LICENSE)

A host-only demonstration of exchanging compact sensor packets between Python
and C++ through a POSIX pseudoterminal (PTY). No microcontroller, physical
serial adapter, sensor or actuator is required. The C++ process simulates
the device. It uses the released [bite-cpp](https://github.com/teruyamato0731/bite-cpp)
and [qstep-cpp](https://github.com/teruyamato0731/qstep-cpp) libraries rather than
duplicating their implementations.

```text
Python host                   PTY                       C++ simulated device
temperature → integer → struct → COBS → 00  ───────→  COBS → bite → qstep
temperature ← integer ← struct ← COBS ← 00  ←───────  COBS ← bite ← qstep
```

The packet format is five bytes, without alignment padding, little endian:

| Field | Type | Meaning |
|---|---|---|
| kind | uint8 | 1 request, 2 response |
| sequence | uint16 | Request identifier, echoed by device |
| temperature_code | int16 | Signed code, 0.125 °C/code, valid codes -800 to +800 |

For example the request for 18.37 °C becomes code 147 (18.375 °C).
The fake device computes `0.9 * requested + 0.2`, quantizes its fake
measurement with qstep, then encodes the response using bite. The Python
host interprets the raw wire payload using `struct.Struct("<BHh")`. COBS
removes zero bytes from the encoded packet; the zero delimiter permits
recovery after malformed or overlong frames. COBS itself does **not** detect
arbitrary corruption; a real protocol would also need an integrity/checksum
mechanism, response timeouts and defined retry/application semantics.

## Run (Linux/WSL)

Requirements: CMake 3.21+, GCC 14+ with C++23, Python 3.10+ and uv.

```sh
cmake -S . -B build
cmake --build build --parallel
uv run --locked python host.py build/device
```

Or, with mise installed and the same prerequisites:

```sh
mise trust
mise run demo
```

Expected output (the device intentionally returns a simulated measurement):

```text
seq=65535 requested=100.000 °C code= 800 received= 90.250 °C code= 722
seq=    0 requested=  0.000 °C code=   0 received=  0.250 °C code=   2
seq=    1 requested= 18.370 °C code= 147 received= 16.750 °C code= 134
seq=    2 requested=-12.400 °C code= -99 received=-11.000 °C code= -88
Malformed frames ignored; four round trips passed.
```

The CMake file fetches bite-cpp v0.7.0 and qstep-cpp v0.1.0 release archives
and a pinned [cobs-c](https://github.com/cmcqueen/cobs-c/tree/387eee8a118158a9f31c0f7fec453aca4b21a288)
commit, all with SHA256 verification. Python uses `cobs==1.2.3` via the locked
environment. COBS-C and Python COBS are MIT-licensed by Craig McQueen;
bite-cpp and qstep-cpp are MIT-licensed. All dependencies are downloaded,
not bundled in this example.

The demo tests four round trips (sequence wrap boundary and negative/positive
values), fragmented and concatenated requests, and rejection/recovery after
wrong-length, malformed, oversized, wrong-kind and invalid-code frames.
It exercises a real byte stream through a PTY, not a physical UART.

## License

[MIT](LICENSE). The physical STM32/Nucleo example is a separate future project; this repository remains a host-only example.
