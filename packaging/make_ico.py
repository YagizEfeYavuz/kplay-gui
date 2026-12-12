"""Tek bir 256x256 PNG'yi .ico dosyasına sarar (Windows Vista ve sonrası)."""

import struct
import sys
from pathlib import Path

png = Path(sys.argv[1]).read_bytes()
header = struct.pack("<HHHBBBBHHII", 0, 1, 1, 0, 0, 0, 0, 1, 32, len(png), 22)
Path(sys.argv[2]).write_bytes(header + png)
