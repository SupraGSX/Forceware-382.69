"""Execute the original and repaired x86 insertion sort in Unicorn."""
import random, struct
from pathlib import Path
import pefile
from unicorn import Uc, UcError, UC_ARCH_X86, UC_MODE_32, UC_HOOK_MEM_INVALID
from unicorn.x86_const import *
import argparse
import functools

SIZE = 0x13ab4
def word(value):
    return struct.pack('<I', value)

def records(keys, seed):
    rng = random.Random(seed)
    result = bytearray(rng.randbytes(SIZE * len(keys)))
    for index, key in enumerate(keys):
        offset = index * SIZE
        result[offset+0x50:offset+0x54] = word(1 + index % 8)
        result[offset+0x9c:offset+0xa0] = word(key)
        for child in range(8):
            position = offset + 0x54 + child * 0x274c + 0x64
            result[position:position+4] = word(index % 4)
    return bytes(result)

@functools.lru_cache(None)
def mapped(binary, base):
    pe = pefile.PE(data=binary)
    if base != pe.OPTIONAL_HEADER.ImageBase:
        pe.relocate_image(base)
    return bytes(pe.get_memory_mapped_image())

def execute(binary, content, reserve, base=0x10000000):
    image = mapped(bytes(binary), base)
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(base, (len(image)+4095)&~4095)
    uc.mem_write(base, image)
    data = 0x30000000
    uc.mem_map(data-4096, (len(content)+12287)&~4095)
    uc.mem_write(data-8, b'ABCDEFGH' + content + b'IJKLMNOP')
    top = 0x50000000
    uc.mem_map(top-reserve, reserve)
    # Model the observed native caller's live 0x544c frame plus call overhead.
    esp = top - 0x5500
    stop = base + 0x1000
    uc.mem_write(esp, word(stop)+word(data+len(content))+word(0))
    uc.reg_write(UC_X86_REG_ESP, esp)
    uc.reg_write(UC_X86_REG_ECX, data)
    saved = [(UC_X86_REG_EBP, 0x12345678), (UC_X86_REG_EBX, 0x24681357),
             (UC_X86_REG_ESI, 0x13572468), (UC_X86_REG_EDI, 0x98765432)]
    for register, value in saved:
        uc.reg_write(register, value)
    fault = []
    def invalid(u, access, address, size, value, unused):
        fault.append(dict(rva=u.reg_read(UC_X86_REG_EIP)-base, address=address))
        return False
    uc.hook_add(UC_HOOK_MEM_INVALID, invalid)
    try:
        uc.emu_start(base+0x4ba0f, stop, count=20000000)
    except UcError:
        if fault:
            return None, fault[0]
        raise
    assert uc.reg_read(UC_X86_REG_EIP) == stop, 'Instruction budget exhausted'
    assert uc.reg_read(UC_X86_REG_ESP) == esp+4
    for register, value in saved:
        assert uc.reg_read(register) == value, 'Callee-saved register changed'
    assert uc.mem_read(data-8, 8) == b'ABCDEFGH'
    assert uc.mem_read(data+len(content), 8) == b'IJKLMNOP'
    return bytes(uc.mem_read(data, len(content))), None

def main():
    from hashlib import sha256
    parser = argparse.ArgumentParser()
    parser.add_argument('original', type=Path)
    parser.add_argument('release', type=Path)
    args = parser.parse_args()
    original = args.original.read_bytes()
    fixed = args.release.read_bytes()
    if not __debug__:
        raise RuntimeError("Tests require Python assertions")
    assert sha256(original).hexdigest() == '8a96728ea419006b2ed63091213e6c0a2694b494a874e70694892635a7e94af9'
    assert sha256(fixed).hexdigest() == '399af62609468bc5ed56fb5b8f0fd047d35f50b182500412badc69e4b8f041a7'
    cases = [[], [1], [0,1], [1,0], [1,1], [0xffffffff,0,0x80000000,0x7fffffff],
             [3,1,2], list(range(16)), list(range(16))[::-1]]
    rng = random.Random(413)
    cases += [[rng.randrange(2**32) for _ in range(rng.randrange(2,17))] for _ in range(25)]
    cases += [list(range(32))[::-1], [42]*32, [9,0,9,2,0,1]]
    passed = 0
    for index, keys in enumerate(cases):
        content = records(keys, index)
        reference, failure = execute(original, content, 0x100000)
        assert failure is None
        order = sorted(range(len(keys)), key=keys.__getitem__)
        # The native assignments retain padding and inactive children in place.
        # Check active fields independently, then compare every byte to native output.
        for i, j in enumerate(order):
            assert reference[i*SIZE:i*SIZE+16] == content[j*SIZE:j*SIZE+16]
            assert reference[i*SIZE+0x50:i*SIZE+0x54] == word(1 + j % 8)
            assert reference[i*SIZE+0x9c:i*SIZE+0xa0] == word(keys[j])
        for base in [0x10000000, 0x18000000]:
            actual, failure = execute(fixed, content, 0x40000, base)
            assert failure is None, failure
            assert actual == reference, ('Native output mismatch', index)
            passed += 1
    _, fault = execute(original, records([1,0], 42), 0x40000)
    assert fault and fault['rva'] == 0x284c27, fault
    print(passed, "x86 sort cases passed at two image bases. Original stack failure reproduced.")

if __name__ == '__main__':
    main()
