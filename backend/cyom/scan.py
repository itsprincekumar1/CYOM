"""Read an upload from stdin. Exit 0 for clean, 1 for blocked, 2 for scanner failure."""
import ctypes as ct
import subprocess
import sys


def windows_scan(data, suffix):
    amsi = ct.WinDLL("amsi.dll")
    context = ct.c_void_p()
    if amsi.AmsiInitialize("CYOM", ct.byref(context)) != 0:
        return 2
    try:
        result = ct.c_uint(0xFFFFFFFF)
        hr = amsi.AmsiScanBuffer(context, ct.c_char_p(data), len(data),
                                "upload." + suffix, None, ct.byref(result))
        if hr != 0:
            return 2
        return 0 if result.value in (0, 1) else 1
    finally:
        amsi.AmsiUninitialize(context)


if __name__ == "__main__":
    data = sys.stdin.buffer.read()
    if sys.platform == "win32":
        try:
            code = windows_scan(data, sys.argv[1])
        except Exception:
            code = 2
    else:
        try:
            code = subprocess.run(["clamscan", "--no-summary", "-"], input=data,
                                  timeout=45, stdout=subprocess.DEVNULL).returncode
        except (OSError, subprocess.TimeoutExpired):
            code = 2
    sys.exit(code)
