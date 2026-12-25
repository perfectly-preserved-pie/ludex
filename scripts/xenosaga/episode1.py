"""Read Java class constants and direct method calls in Episode I FL00 field volumes."""

import re
from struct import calcsize, unpack_from


def calls(path, bindings=None, messages=None):
    data = path.read_bytes()
    for magic in re.finditer(b"\xca\xfe\xba\xbe", data):
        pos = magic.start() + 8

        def read(fmt):
            nonlocal pos

            value = unpack_from(">" + fmt, data, pos)
            pos += calcsize(">" + fmt)
            return value[0] if len(value) == 1 else value

        pool = [None]
        for i in range(read("H") - 1):
            tag = read("B")
            if tag == 1:
                value = read(f"{read('H')}s").decode("ascii", "replace").rstrip(chr(0))
            else:
                value = read(
                    {
                        3: "i",
                        4: "f",
                        7: "H",
                        8: "H",
                        9: "HH",
                        10: "HH",
                        11: "HH",
                        12: "HH",
                    }[tag]
                )
            pool.append(value)
        arrays = {}
        read("HHH")
        count = read("H")
        pos += 2 * count
        for _ in range(2):
            for _ in range(read("H")):
                read("HHH")
                for _ in range(read("H")):
                    name, size = read("HI")
                    if pool[name] == "Code":
                        length = unpack_from(">I", data, pos + 4)[0]
                        yield from instructions(data[pos + 8 : pos + 8 + length], pool, pos + 8, bindings, arrays, messages)
                    pos += size


def instructions(code, pool, start, bindings=None, arrays=None, messages=None):
    # A hidden pickup is stored in a Java instance field. A later breakable
    # constructor takes the part serial, its kind and the same field.
    fields = {}
    linked = {}
    previous = []
    pc = 0
    values = []
    while pc < len(code):
        op = code[pc]
        n = 1
        if op in (16, 18, 169, 188) or 21 <= op <= 25 or 54 <= op <= 58:
            n = 2
        elif op in (17, 19, 20, 132, 187, 189, 192, 193, 198, 199) or 153 <= op <= 168 or 178 <= op <= 184:
            n = 3
        elif op in (185, 200, 201):
            n = 5
        elif op == 197:
            n = 4
        elif op == 196:
            n = 6 if code[pc + 1] == 132 else 4
        elif op in (170, 171):
            p = (pc + 4) & ~3
            a = unpack_from(">i", code, p + 4)[0]
            if op == 170:
                b = unpack_from(">i", code, p + 8)[0]
            n = p - pc + (12 + 4 * (b - a + 1) if op == 170 else 8 + 8 * a)
        if n <= 0:
            raise ValueError("Bad switch")
        raw = code[pc + 1 : pc + n]
        if messages is not None and op == 181 and code[pc - 1] == 83:
            # Java int[] message initializers end with iastore, putfield.
            cursor = pc - 1
            entries = {}
            while cursor >= 4 and code[cursor] == 83:
                load = cursor - (2 if code[cursor - 2] == 18 else 3)
                if code[load] not in (18, 19) or code[load - 2] != 89 or not 3 <= code[load - 1] <= 8:
                    break
                entries[code[load - 1] - 3] = int.from_bytes(code[load + 1:cursor], "big")
                cursor = load - 3
            arrays[int.from_bytes(raw, "big")] = entries
        if op == 1 or 11 <= op <= 13:
            values.append(None if op == 1 else float(op - 11))
        elif 2 <= op <= 8:
            values.append(op - 3)
        elif op in (16, 17):
            values.append(int.from_bytes(raw, "big", signed=True))
        elif op in (18, 19):
            values.append(pool[int.from_bytes(raw, "big")])
        else:
            if 182 <= op <= 184:
                owner, signature = pool[int.from_bytes(raw, "big")]
                method, desc = pool[signature]
                args = re.findall(r"\[*(?:L[^;]+;|.)", pool[desc].split(")")[0][1:])
                literal = values[-len(args) :] if args and len(args) <= len(values) else None
                name = pool[pool[owner]] + "." + pool[method]
                if messages is not None and name == "xeno/util/Window.print" and pc >= 4:
                    if code[pc - 4] == 180 and 3 <= code[pc - 1] <= 8:
                        field = int.from_bytes(code[pc - 3:pc - 1], "big")
                        messages[start + pc] = arrays.get(field, {}).get(code[pc - 1] - 3)
                if name == "xeno/Uwamono.<init>":
                    if literal and len(literal) == 6 and code[pc + 3 : pc + 4] == b"\xb5":  # putfield
                        slot = code[pc + 4 : pc + 6]
                        fields[slot] = start + pc
                    if pool[desc] in ("(ISLxeno/Uwamono;)V", "(ISCLxeno/Uwamono;)V"):
                        if code[pc - 4 : pc - 2] == b"\x2a\xb4":  # aload_0, getfield
                            pickup = fields.get(code[pc - 2 : pc])
                            count = len(args) - 1
                            if pickup and len(previous) >= count and isinstance(previous[-count], int):
                                linked.setdefault(pickup, []).append((previous[-count], start + pc))
                yield start + pc, name, literal
            if op == 42:
                previous = values.copy()
            elif op != 180:
                previous = []
            values.clear()
        pc += n

    if bindings is not None:
        bindings.update({key: found[0] for key, found in linked.items() if len(found) == 1})
