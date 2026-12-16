"""Pinned NvCpl insertion-sort stack repair. Offline use only."""
import hashlib
import struct
import pefile

INPUTS = {
    '8a96728ea419006b2ed63091213e6c0a2694b494a874e70694892635a7e94af9',
}
SITES = [(0x4ba62, -0x13ac0), (0x4bb12, -0x13abc)]

def patch(data):
    if hashlib.sha256(data).hexdigest() not in INPUTS:
        raise ValueError("Expected the November 9 x86 Control Panel")
    pe = pefile.PE(data=data)
    result = bytearray(data)
    edits = []
    for rva, current in SITES:
        offset = pe.get_offset_from_rva(rva)
        # The local candidate is inline. EBX must point at it on return.
        code = (b'\x8d\x9d' + struct.pack('<i', -0x13ab8)
                + b'\x8b\x83\x9c\x00\x00\x00'
                + b'\x8b\x95' + struct.pack('<i', current)
                + b'\x3b\x82\x9c\x00\x00\x00\x0f\x92\xc0')
        code = code.ljust(59, b'\x90')
        edits.append(dict(rva=rva, offset=offset,
                          before=data[offset:offset+59].hex(), after=code.hex()))
        result[offset:offset+59] = code
    output = pefile.PE(data=bytes(result))
    output.OPTIONAL_HEADER.CheckSum = output.generate_checksum()
    return output.write(), edits
