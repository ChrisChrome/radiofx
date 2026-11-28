#!/usr/bin/env python3
"""
radiofx.py - live "digital radio" voice effect.

mic -> 8 kHz mono -> Codec2 encode -> (optional bit errors) -> Codec2 decode
    -> band-pass (+ optional noise) -> virtual audio cable -> Discord/OBS/etc.

Install:
    pip install sounddevice numpy scipy pycodec2
    (pycodec2 needs libcodec2; if pip can't build it, see notes in chat)

Usage:
    python radiofx.py --list
    python radiofx.py --in "Microphone" --out "CABLE Input"
    python radiofx.py --in 1 --out 7 --mode 1200 --ber 0.002 --noise 0.01

Then pick "CABLE Output" (VB-Cable) or "Voicemeeter Output" as the
microphone in the app you want to talk through.
"""
import argparse
import sys

import numpy as np
import sounddevice as sd
from scipy.signal import butter, sosfilt, sosfilt_zi

try:
    import pycodec2
except ImportError:
    sys.exit("pycodec2 not found. Try: pip install pycodec2 (needs libcodec2)")

RATE = 8000  # Codec2 is fixed at 8 kHz


def find_device(spec, kind):
    """Accept an index or a case-insensitive name substring."""
    if spec is None:
        return None
    if spec.isdigit():
        return int(spec)
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    matches = [
        i for i, d in enumerate(sd.query_devices())
        if spec.lower() in d["name"].lower() and d[key] > 0
    ]
    if not matches:
        sys.exit(f"No {kind} device matching '{spec}'. Use --list.")
    return matches[0]


def main():
    ap = argparse.ArgumentParser(description="Live Codec2 radio voice effect")
    ap.add_argument("--list", action="store_true", help="list audio devices and exit")
    ap.add_argument("--in", dest="indev", help="input device (index or name substring)")
    ap.add_argument("--out", dest="outdev", help="output device (index or name substring)")
    ap.add_argument("--mode", type=int, default=2400,
                    help="Codec2 bitrate: 3200, 2400, 1600, 1400, 1300, 1200, 700 (default 2400)")
    ap.add_argument("--ber", type=float, default=0.0,
                    help="bit error rate, e.g. 0.001 = weak signal (default 0)")
    ap.add_argument("--noise", type=float, default=0.0,
                    help="white noise level 0..1, e.g. 0.01 (default 0)")
    ap.add_argument("--gain", type=float, default=1.0, help="output gain (default 1.0)")
    ap.add_argument("--no-filter", action="store_true", help="disable 300-3000 Hz band-pass")
    ap.add_argument("--bypass", action="store_true", help="skip the codec (A/B comparison)")
    args = ap.parse_args()

    if args.list:
        print(sd.query_devices())
        return

    c2 = pycodec2.Codec2(args.mode)
    spf = c2.samples_per_frame()
    bpf = c2.bytes_per_frame()
    print(f"Codec2 {args.mode} bps: {spf} samples -> {bpf} bytes per frame "
          f"({1000 * spf // RATE} ms)")

    sos = butter(4, [300, 3000], btype="bandpass", fs=RATE, output="sos")
    zi = sosfilt_zi(sos) * 0.0
    rng = np.random.default_rng()
    state = {"zi": zi}

    def corrupt(data: bytes) -> bytes:
        bits = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
        flips = rng.random(bits.size) < args.ber
        return np.packbits(bits ^ flips).tobytes()

    def callback(indata, outdata, frames, time, status):
        if status:
            print(status, file=sys.stderr)
        pcm = indata[:, 0]
        if frames != spf:  # shouldn't happen, but don't crash the stream
            outdata.fill(0)
            return

        if args.bypass:
            y = pcm.copy()
        else:
            samples = np.clip(pcm * 32767, -32768, 32767).astype(np.int16)
            packet = c2.encode(samples)
            if args.ber > 0:
                packet = corrupt(packet)
            decoded = c2.decode(packet)
            y = np.asarray(decoded, dtype=np.float32) / 32768.0

        if not args.no_filter:
            y, state["zi"] = sosfilt(sos, y, zi=state["zi"])
        if args.noise > 0:
            y = y + rng.normal(0, args.noise, y.shape)

        y = np.clip(y * args.gain, -1.0, 1.0)
        outdata[:] = y[:, None]  # same signal on every output channel

    indev = find_device(args.indev, "input")
    outdev = find_device(args.outdev, "output")

    with sd.Stream(
        samplerate=RATE,
        blocksize=spf,
        device=(indev, outdev),
        channels=(1, 2),  # mono in, stereo out
        dtype="float32",
        latency="low",
        callback=callback,
    ):
        print("Running. Press Ctrl+C to stop.")
        print("Tip: use headphones, or the output will feed back into your mic.")
        try:
            while True:
                sd.sleep(1000)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()