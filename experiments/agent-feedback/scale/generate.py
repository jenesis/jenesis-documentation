#!/usr/bin/env python3
"""generate.py <maven|jenesis|cargo> <K> <folder> [--fixed] [--bug <name>] [--hidden <folder>]

Writes the Kestrel library with K modules (1, 8, 40 or 120) as a project of one build tool. The same call always
writes the same bytes. The modules of a smaller K are among those of a larger one and are the same files there,
except `convert`, which registers what the modules below it contribute; K=1 is the code of K=8 in one module.

  --fixed            writes the project with the reference fix of the bug in `rangeset`
  --bug <name>       the bug the project carries: adjacent (the default), or window, whose fix in `rangeset` also
                     corrects what tests of `calendar` and `planner` expect
  --hidden <folder>  also writes the hidden tests into that folder, in the layout of the tool, to lay over a tree
"""
import math
import os
import sys
import zlib
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "templates")
SIZES = (1, 8, 40, 120)
JUNIT = "6.1.3"

# ---------------------------------------------------------------------------------------------------------------
# The catalogue: every module with its family, the modules it is built on, and the smallest K that holds it.
# ---------------------------------------------------------------------------------------------------------------

UNITS = {
    # name: (class, quantity, base constant, [(constant, symbol, factor)], example)
    "duration": ("Duration", "duration", "S", [("MS", "ms", "1/1000"), ("S", "s", "1"), ("MIN", "min", "60"),
                                                ("H", "h", "3600"), ("D", "d", "86400"), ("WK", "wk", "604800")]),
    "length": ("Length", "length", "M", [("MM", "mm", "1/1000"), ("CM", "cm", "1/100"), ("M", "m", "1"),
                                          ("KM", "km", "1000"), ("IN", "in", "127/5000"), ("FT", "ft", "381/1250"),
                                          ("YD", "yd", "1143/1250"), ("MI", "mi", "201168/125")]),
    "mass": ("Mass", "mass", "G", [("MG", "mg", "1/1000"), ("G", "g", "1"), ("KG", "kg", "1000"),
                                    ("T", "t", "1000000"), ("OZ", "oz", "45359237/1600000"),
                                    ("LB", "lb", "45359237/100000")]),
    "datasize": ("DataSize", "data size", "B", [("B", "B", "1"), ("KB", "kB", "1000"), ("MB", "MB", "1000000"),
                                                 ("GB", "GB", "1000000000"), ("KIB", "KiB", "1024"),
                                                 ("MIB", "MiB", "1048576"), ("GIB", "GiB", "1073741824")]),
    "area": ("Area", "area", "M2", [("MM2", "mm2", "1/1000000"), ("CM2", "cm2", "1/10000"), ("M2", "m2", "1"),
                                     ("HA", "ha", "10000"), ("KM2", "km2", "1000000")]),
    "volume": ("Volume", "volume", "L", [("ML", "ml", "1/1000"), ("CL", "cl", "1/100"), ("L", "l", "1"),
                                          ("HL", "hl", "100"), ("M3", "m3", "1000")]),
    "speed": ("Speed", "speed", "MPS", [("MPS", "m/s", "1"), ("KMH", "km/h", "5/18"), ("KN", "kn", "463/900"),
                                         ("MPH", "mph", "1397/3125")]),
    "pressure": ("Pressure", "pressure", "PA", [("PA", "Pa", "1"), ("HPA", "hPa", "100"), ("KPA", "kPa", "1000"),
                                                 ("BAR", "bar", "100000"), ("ATM", "atm", "101325"),
                                                 ("PSI", "psi", "6894757/1000")]),
    "energy": ("Energy", "energy", "J", [("J", "J", "1"), ("KJ", "kJ", "1000"), ("WH", "Wh", "3600"),
                                          ("KWH", "kWh", "3600000"), ("CAL", "cal", "523/125"),
                                          ("KCAL", "kcal", "4184")]),
    "power": ("Power", "power", "W", [("W", "W", "1"), ("KW", "kW", "1000"), ("MW", "MW", "1000000"),
                                       ("HP", "hp", "7457/10")]),
    "angle": ("Angle", "angle", "DEG", [("ARCSEC", "arcsec", "1/3600"), ("ARCMIN", "arcmin", "1/60"),
                                         ("DEG", "deg", "1"), ("GRAD", "grad", "9/10"), ("TURN", "turn", "360")]),
    "frequency": ("Frequency", "frequency", "HZ", [("RPM", "rpm", "1/60"), ("HZ", "Hz", "1"), ("KHZ", "kHz", "1000"),
                                                    ("MHZ", "MHz", "1000000"), ("GHZ", "GHz", "1000000000")]),
    "force": ("Force", "force", "N", [("DYN", "dyn", "1/100000"), ("N", "N", "1"), ("KN", "kN", "1000"),
                                       ("KGF", "kgf", "196133/20000"), ("LBF", "lbf", "2224111/500000")]),
}

CODECS = {
    # name: (class, title, bits, alphabet, padded, case sensitive)
    "hex": ("Hex", "hexadecimal", 4, "0123456789abcdef", False, False),
    "base32": ("Base32", "Base32", 5, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", True, False),
    "base64": ("Base64", "Base64", 6, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", True, True),
    "base32hex": ("Base32Hex", "Base32 with the extended hexadecimal alphabet", 5,
                  "0123456789ABCDEFGHIJKLMNOPQRSTUV", True, False),
    "crockford": ("Crockford", "Crockford Base32", 5, "0123456789ABCDEFGHJKMNPQRSTVWXYZ", False, False),
    "zbase32": ("ZBase32", "z-base-32", 5, "ybndrfg8ejkmcpqxot1uwisza345h769", False, False),
    "base64url": ("Base64Url", "URL-safe Base64", 6,
                  "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", False, True),
}

CRCS = {
    # name: (class, title, width, polynomial, initial, reflect in, reflect out, xor out, published check value)
    "crc32": ("Crc32", "CRC-32", 32, 0x04C11DB7, 0xFFFFFFFF, True, True, 0xFFFFFFFF, 0xCBF43926),
    "crc16ccitt": ("Crc16Ccitt", "CRC-16/CCITT-FALSE", 16, 0x1021, 0xFFFF, False, False, 0, 0x29B1),
    "crc8": ("Crc8", "CRC-8", 8, 0x07, 0, False, False, 0, 0xF4),
    "crc32c": ("Crc32c", "CRC-32C", 32, 0x1EDC6F41, 0xFFFFFFFF, True, True, 0xFFFFFFFF, 0xE3069283),
    "crc16arc": ("Crc16Arc", "CRC-16/ARC", 16, 0x8005, 0, True, True, 0, 0xBB3D),
    "crc16xmodem": ("Crc16Xmodem", "CRC-16/XMODEM", 16, 0x1021, 0, False, False, 0, 0x31C3),
    "crc16modbus": ("Crc16Modbus", "CRC-16/MODBUS", 16, 0x8005, 0xFFFF, True, True, 0, 0x4B37),
    "crc8maxim": ("Crc8Maxim", "CRC-8/MAXIM", 8, 0x31, 0, True, True, 0, 0xA1),
    "crc32mpeg2": ("Crc32Mpeg2", "CRC-32/MPEG-2", 32, 0x04C11DB7, 0xFFFFFFFF, False, False, 0, 0x0376E6E7),
    "crc32bzip2": ("Crc32Bzip2", "CRC-32/BZIP2", 32, 0x04C11DB7, 0xFFFFFFFF, False, False, 0xFFFFFFFF, 0xFC891918),
}

HASHES = {
    # name: (class, title, bits, basis, prime, step)
    "fnv1a": ("Fnv1a", "FNV-1a", 32, 0x811C9DC5, 0x01000193, "xor_mul"),
    "djb2": ("Djb2", "djb2", 32, 5381, 33, "mul_add"),
    "fnv1": ("Fnv1", "FNV-1", 32, 0x811C9DC5, 0x01000193, "mul_xor"),
    "fnv164": ("Fnv164", "64-bit FNV-1", 64, 0xCBF29CE484222325, 0x100000001B3, "mul_xor"),
    "fnv1a64": ("Fnv1a64", "64-bit FNV-1a", 64, 0xCBF29CE484222325, 0x100000001B3, "xor_mul"),
    "djb2a": ("Djb2a", "djb2a", 32, 5381, 33, "mul_xor"),
    "sdbm": ("Sdbm", "sdbm", 32, 0, 65599, "mul_add"),
}

RANDOMS = {
    # name: (class, title, state bits, multiplier, increment, shift, bits a step yields)
    "java48": ("Java48", "48-bit java.util.Random", 48, 0x5DEECE66D, 0xB, 16, 32),
    "mmix": ("Mmix", "MMIX", 64, 6364136223846793005, 1442695040888963407, 32, 32),
    "nr32": ("Nr32", "Numerical Recipes", 32, 1664525, 1013904223, 0, 32),
    "ansic": ("AnsiC", "ANSI C example", 32, 1103515245, 12345, 16, 15),
    "msvc": ("Msvc", "Microsoft C runtime", 32, 214013, 2531011, 16, 15),
    "borland": ("Borland", "Borland C", 32, 22695477, 1, 16, 16),
    "musl": ("Musl", "musl", 64, 6364136223846793005, 1, 33, 31),
}

BOOKINGS = {
    # name: (class, singular, plural, what its capacity counts, slot minutes, three names in order, report unit)
    "rooms": ("Room", "room", "rooms", "seats", 30, ("attic", "boardroom", "hall"), ("H", "h", 1)),
    "vehicles": ("Vehicle", "vehicle", "vehicles", "passengers", 60, ("car", "minibus", "truck"), ("H", "h", 0)),
    "desks": ("Desk", "desk", "desks", "screens", 60, ("bay-desk", "corner-desk", "long-desk"), ("D", "d", 2)),
    "courts": ("Court", "court", "courts", "players", 30, ("centre", "north", "south"), ("H", "h", 1)),
    "labs": ("Lab", "lab", "labs", "benches", 15, ("chem", "optics", "wet"), ("MIN", "min", 0)),
    "studios": ("Studio", "studio", "studios", "performers", 30, ("booth", "live-room", "stage"), ("H", "h", 2)),
    "bays": ("Bay", "bay", "bays", "pallets", 20, ("bay-1", "bay-2", "bay-3"), ("MIN", "min", 0)),
    "berths": ("Berth", "berth", "berths", "moorings", 60, ("east-quay", "north-quay", "west-quay"), ("D", "d", 1)),
    "gates": ("Gate", "gate", "gates", "stands", 10, ("gate-a", "gate-b", "gate-c"), ("MIN", "min", 0)),
    "lanes": ("Lane", "lane", "lanes", "swimmers", 15, ("lane-1", "lane-2", "lane-3"), ("H", "h", 2)),
    "tables": ("Table", "table", "tables", "covers", 30, ("alcove", "terrace", "window"), ("H", "h", 1)),
    "pitches": ("Pitch", "pitch", "pitches", "teams", 60, ("astro", "grass", "indoor"), ("H", "h", 0)),
    "cabins": ("Cabin", "cabin", "cabins", "beds", 60, ("birch", "cedar", "pine"), ("D", "d", 1)),
    "booths": ("Booth", "booth", "booths", "callers", 15, ("booth-1", "booth-2", "booth-3"), ("MIN", "min", 0)),
    "docks": ("Dock", "dock", "docks", "trailers", 20, ("dock-a", "dock-b", "dock-c"), ("H", "h", 2)),
    "theatres": ("Theatre", "theatre", "theatres", "surgeons", 30, ("minor", "theatre-1", "theatre-2"), ("H", "h", 1)),
    "kitchens": ("Kitchen", "kitchen", "kitchens", "cooks", 60, ("bakery", "main", "prep"), ("H", "h", 0)),
    "workshops": ("Workshop", "workshop", "workshops", "benches", 30, ("metal", "paint", "wood"), ("H", "h", 1)),
    "simulators": ("Simulator", "simulator", "simulators", "trainees", 20, ("fixed-base", "full-motion", "procedure"),
                   ("MIN", "min", 0)),
}

ALLOCS = {
    # name: (class, plural, first, limit, alignment)
    "ports": ("Port", "ports", 1024, 65536, 1),
    "blocks": ("Block", "blocks", 0, 1 << 20, 8),
    "ids": ("Id", "ids", 1, 1 << 31, 1),
    "pages": ("Page", "pages", 16, 1 << 18, 4),
    "channels": ("Channel", "channels", 1, 32768, 1),
    "seats": ("Seat", "seats", 100, 50100, 2),
    "tickets": ("Ticket", "tickets", 100000, 1000000, 10),
    "handles": ("Handle", "handles", 3, 1 << 16, 1),
}

# What each tier adds, in the order the modules are listed in a build file.
TIERS = {
    8: {"units": ["duration"], "codec": [], "crc": [], "hash": ["fnv1a"], "random": [], "booking": [], "alloc": []},
    40: {"units": ["length", "mass", "datasize"], "codec": ["hex", "base32", "base64"],
         "crc": ["crc32", "crc16ccitt"], "hash": ["djb2"], "random": ["java48", "mmix"],
         "booking": ["rooms", "vehicles", "desks", "courts", "labs"], "alloc": ["ports", "blocks", "ids", "pages", "channels"]},
    120: {"units": ["area", "volume", "speed", "pressure", "energy", "power", "angle", "frequency", "force"],
          "codec": ["base32hex", "crockford", "zbase32", "base64url"],
          "crc": ["crc8", "crc32c", "crc16arc", "crc16xmodem", "crc16modbus", "crc8maxim", "crc32mpeg2", "crc32bzip2"],
          "hash": ["fnv1", "fnv164", "fnv1a64", "djb2a", "sdbm"],
          "random": ["nr32", "ansic", "msvc", "borland", "musl"],
          "booking": ["studios", "bays", "berths", "gates", "lanes", "tables", "pitches", "cabins", "booths", "docks",
                      "theatres", "kitchens", "workshops", "simulators"],
          "alloc": ["seats", "tickets", "handles"]},
}
# A hash at K=40 and above has its Bloom filter, a generator its sampler, a checksum its frames.
PAIRED_FROM = 40


class Module:
    def __init__(self, name, family, variant, requires):
        self.name, self.family, self.variant, self.requires = name, family, variant, requires
        self.package = "kestrel." + name.replace("-", ".")


def catalogue(k):
    """The modules of size k, each after the modules it is built on."""
    size = 8 if k == 1 else k
    present = {family: [] for family in TIERS[8]}
    for tier in (8, 40, 120):
        if tier <= size:
            for family, names in TIERS[tier].items():
                present[family] += names
    modules = [Module("numeric", "numeric", None, [])]
    modules += [Module("units-" + n, "units", n, ["numeric"]) for n in present["units"]]
    modules += [Module("codec-" + n, "codec", n, []) for n in present["codec"]]
    contributors = [m.name for m in modules if m.family in ("units", "codec")]
    modules.append(Module("convert", "convert", contributors, ["numeric"] + contributors))
    modules.append(Module("range", "range", None, ["convert"]))
    modules.append(Module("rangeset", "rangeset", None, ["range"]))
    modules.append(Module("calendar", "calendar", None, ["rangeset", "range"]))
    modules.append(Module("planner", "planner", None, ["calendar", "rangeset", "range"]))
    paired = size >= PAIRED_FROM
    for n in present["booking"]:
        modules.append(Module("booking-" + n, "booking", n, ["planner", "calendar", "range"]))
        modules.append(Module("report-" + n, "report", n, ["booking-" + n, "planner", "range", "units-duration", "calendar"]))
    modules += [Module("alloc-" + n, "alloc", n, ["rangeset", "range"]) for n in present["alloc"]]
    for n in present["crc"]:
        modules.append(Module("crc-" + n, "crc", n, []))
        modules.append(Module("frame-" + n, "frame", n, ["crc-" + n]))
    for n in present["hash"]:
        modules.append(Module("hash-" + n, "hash", n, []))
        if paired:
            modules.append(Module("bloom-" + n, "bloom", n, ["hash-" + n]))
    for n in present["random"]:
        modules.append(Module("random-" + n, "random", n, []))
        modules.append(Module("sample-" + n, "sample", n, ["random-" + n]))
    assert len(modules) == size, (size, len(modules))
    return modules


def seed(module):
    return zlib.crc32(module.name.encode()) + 1


# ---------------------------------------------------------------------------------------------------------------
# Reference implementations, from which the expected values of the generated tests are computed.
# ---------------------------------------------------------------------------------------------------------------

MASK64 = (1 << 64) - 1


def noise(length, state):
    out = bytearray()
    for _ in range(length):
        state = (state * 6364136223846793005 + 1442695040888963407) & MASK64
        out.append(state >> 56)
    return bytes(out)


def codec_encode(data, bits, alphabet, padded):
    text, buffer, have = [], 0, 0
    for byte in data:
        buffer = buffer << 8 | byte
        have += 8
        while have >= bits:
            have -= bits
            text.append(alphabet[buffer >> have & (1 << bits) - 1])
        buffer &= (1 << have) - 1
    if have:
        text.append(alphabet[buffer << bits - have & (1 << bits) - 1])
    group = {5: 8, 6: 4}.get(bits, 2)
    while padded and len(text) % group:
        text.append("=")
    return "".join(text)


def reflect(value, bits):
    return int(format(value, "0%db" % bits)[::-1], 2)


def crc(data, width, poly, init, refin, refout, xorout):
    mask, top, register = (1 << width) - 1, 1 << width - 1, init
    for byte in data:
        register ^= (reflect(byte, 8) if refin else byte) << width - 8
        for _ in range(8):
            register = (register << 1 ^ poly) & mask if register & top else register << 1 & mask
    return (reflect(register, width) if refout else register) ^ xorout


def hash_of(data, bits, basis, prime, step):
    mask, h = (1 << bits) - 1, basis
    for byte in data:
        if step == "xor_mul":
            h = (h ^ byte) * prime
        elif step == "mul_xor":
            h = h * prime ^ byte
        else:
            h = h * prime + byte
        h &= mask
    return h


class Lcg:
    def __init__(self, seed, variant):
        _, _, self.bits, self.a, self.c, self.shift, self.out = RANDOMS[variant]
        self.mask = (1 << self.bits) - 1
        self.state = seed & self.mask

    def step(self):
        self.state = (self.state * self.a + self.c) & self.mask
        return self.state >> self.shift & (1 << self.out) - 1

    def next(self, bits):
        drawn, have = 0, 0
        while have < bits:
            drawn = drawn << self.out | self.step()
            have += self.out
        return drawn >> have - bits

    def next_int(self, bound):
        if bound & -bound == bound:
            return bound * self.next(31) >> 31
        limit = (1 << 31) - (1 << 31) % bound
        while True:
            drawn = self.next(31)
            if drawn < limit:
                return drawn % bound

    def next_double(self):
        return ((self.next(26) << 27) + self.next(27)) * 2.0 ** -53

    def permutation(self, size):
        values = list(range(size))
        for i in range(size - 1, 0, -1):
            j = self.next_int(i + 1)
            values[i], values[j] = values[j], values[i]
        return values

    def choose(self, size, count):
        chosen = []
        for value in range(size):
            if len(chosen) >= count:
                break
            if self.next_int(size - value) < count - len(chosen):
                chosen.append(value)
        return chosen


def signed32(value):
    return value - (1 << 32) if value >= 1 << 31 else value


def chi_squared(counts, expected):
    total, weight, statistic = sum(counts), 0.0, 0.0
    for share in expected:
        weight += share
    for count, share in zip(counts, expected):
        wanted = share / weight * total
        off = count - wanted
        if wanted > 0:
            statistic += off * off / wanted
    return statistic


# ---------------------------------------------------------------------------------------------------------------
# The values a family's templates are filled with. `data` is language-neutral; the renderers below turn it into
# the text of one language.
# ---------------------------------------------------------------------------------------------------------------

def data_of(module):
    """The language-neutral values of a module: names, parameters and the expected values of its tests."""
    family, variant = module.family, module.variant
    d = {"seed": seed(module)}
    if family == "units":
        cls, quantity, base, units = UNITS[variant]
        by_size = sorted(units, key=lambda u: Fraction(u[2]))
        d.update(cls=cls, quantity=quantity, base=base, units=units,
                 base_symbol=next(u[1] for u in units if u[0] == base),
                 first=units[0], last=units[-1], small=by_size[0], large=by_size[-1],
                 factors=[(a[1], b[1], str(Fraction(a[2]) / Fraction(b[2]))) for a in units for b in units])
    elif family == "codec":
        cls, title, bits, alphabet, padded, sensitive = CODECS[variant]
        texts = ["", "f", "fo", "foo", "foob", "fooba", "foobar", "Kestrel hovers.", "über 9 ≤ 10"]
        full = codec_encode(b"kestrel!!!", bits, alphabet, padded)
        d.update(cls=cls, title=title, bits=bits, alphabet=alphabet, padded=padded, sensitive=sensitive,
                 vectors=[(t, codec_encode(t.encode(), bits, alphabet, padded)) for t in texts],
                 bad_text=full[:3] + "!" + full[4:], bad_position=3, truncated=alphabet[1])
    elif family == "convert":
        d.update(contributors=variant)
    elif family in ("crc", "frame"):
        cls, title, width, poly, init, refin, refout, xorout, check = CRCS[variant]
        args = (width, poly, init, refin, refout, xorout)
        assert crc(b"123456789", *args) == check, variant
        d.update(cls=cls, title=title, width=width, poly=poly, init=init, refin=refin, refout=refout, xorout=xorout,
                 check=check, check_empty=crc(b"", *args),
                 check_text=crc(b"The quick brown fox jumps over the lazy dog", *args),
                 trailer=width // 8, max_payload=65535 if width < 32 else 1 << 20)
    elif family in ("hash", "bloom"):
        cls, title, bits, basis, prime, step = HASHES[variant]
        h = lambda data: hash_of(data, bits, basis, prime, step)
        d.update(cls=cls, title=title, bits=bits, basis=basis, prime=prime, step=step)
        if family == "hash":
            texts = ["", "a", "foobar", "kestrel", "The quick brown fox jumps over the lazy dog"]
            counts = [0] * 61
            for key in range(20000):
                counts[h(("user/%d/profile" % key).encode()) % 61] += 1
            d.update(vectors=[(t, format(h(t.encode()), "0%dx" % (bits // 4))) for t in texts],
                     distinct=len({h(("key-%d" % key).encode()) for key in range(20000)}),
                     least=min(counts), most=max(counts))
        else:
            size = math.ceil(-5000 * math.log(0.01) / (math.log(2) * math.log(2)))
            hashes = max(1, round(size / 5000 * math.log(2)))
            assert (size, hashes) == (47926, 7)
            positions = lambda key: [((h(key) + i * (h(key + b"\x5f") | 1)) & MASK64) % size for i in range(hashes)]
            held, added = set(), 0
            for key in range(5000):
                new = set(positions(("member-%d" % key).encode())) - held
                added += 1 if new else 0
                held |= new
            mistaken = sum(1 for key in range(20000) if set(positions(("stranger-%d" % key).encode())) <= held)
            d.update(set_bits=len(held), added=added, mistaken=mistaken)
    elif family in ("random", "sample"):
        cls, title, bits, a, c, shift, out = RANDOMS[variant]
        d.update(cls=cls, title=title, state_bits=bits, multiplier=a, increment=c, shift=shift, out_bits=out)
        if family == "random":
            first, dice, bounded, total = Lcg(d["seed"], variant), Lcg(d["seed"], variant), Lcg(7, variant), 0
            for rnd in range(30000):
                bounded.next_int(1 + rnd % 1000)
                bounded.next_double()
                total += bounded.next_int(100)
            counts, chooser = [0] * 20, Lcg(11, variant)
            for _ in range(4000):
                for value in chooser.choose(20, 5):
                    counts[value] += 1
            assert all(800 < count < 1200 for count in counts), (variant, counts)
            d.update(first_ints=[signed32(first.next(32)) for _ in range(8)],
                     first_dice=[dice.next_int(6) for _ in range(12)], sum=total,
                     permutation=Lcg(d["seed"], variant).permutation(10))
        else:
            rng, sample = Lcg(d["seed"], variant), []
            for seen in range(1000):
                if seen < 8:
                    sample.append(seen * seen)
                else:
                    slot = rng.next_int(seen + 1)
                    if slot < 8:
                        sample[slot] = seen * seen
            rng, counts = Lcg(77, variant), [0] * 50
            for _ in range(3000):
                kept = []
                for value in range(50):
                    if value < 5:
                        kept.append(value)
                    else:
                        slot = rng.next_int(value + 1)
                        if slot < 5:
                            kept[slot] = value
                for value in kept:
                    counts[value] += 1
            chi = chi_squared(counts, [1.0] * 50)
            assert chi < 120, (variant, chi)
            rng, weights, drawn = Lcg(d["seed"], variant), [1.0, 0.0, 2.0, 3.0, 4.0], [0] * 5
            cumulative = [1.0, 1.0, 3.0, 6.0, 10.0]
            for _ in range(20000):
                point = rng.next_double() * 10.0
                drawn[next(i for i, limit in enumerate(cumulative) if limit > point)] += 1
            assert drawn[1] == 0 and abs(drawn[4] / 20000 - 0.4) < 0.02 and chi_squared(drawn, weights) < 30, (variant, drawn)
            d.update(reservoir=sample, chi_reservoir=chi, weighted=[drawn[0], drawn[2], drawn[3], drawn[4]])
    elif family in ("booking", "report"):
        cls, noun, nouns, capacity, slot, names, report = BOOKINGS[variant]
        d.update(cls=cls, noun=noun, nouns=nouns, capacity_of=capacity, slot=slot, names=names, report=report)
    elif family == "alloc":
        cls, things, first, limit, alignment = ALLOCS[variant]
        d.update(cls=cls, things=things, first=first, limit=limit, alignment=alignment)
    return d


def java_string(text):
    return '"' + "".join(c if 32 <= ord(c) < 127 and c not in '"\\' else "\\u%04x" % ord(c) for c in text) + '"'


def java_rows(rows):
    return "\n".join("            {" + ", ".join(java_string(cell) for cell in row) + "}," for row in rows)


def java_bool(value):
    return "true" if value else "false"


def java_values(module, modules):
    """The placeholders of a module's Java templates."""
    d, family = data_of(module), module.family
    v = {"PKG": module.package, "SEED": str(d["seed"])}
    if family == "units":
        v.update({
            "Q": d["cls"], "quantity": d["quantity"], "BASESYMBOL": d["base_symbol"], "BASECONST": d["base"],
            "UNIT_CONSTANTS": ",\n".join('    %s("%s", "%s")' % unit for unit in d["units"]) + ";",
            "EXAMPLE": "12.5 " + d["units"][-1][1], "FACTOR_ROWS": java_rows(d["factors"]),
            "FIRSTCONST": d["first"][0], "FIRSTSYMBOL": d["first"][1], "LASTCONST": d["last"][0],
            "LASTSYMBOL": d["last"][1], "SMALLCONST": d["small"][0], "LARGECONST": d["large"][0]})
    elif family == "codec":
        v.update({
            "Name": d["cls"], "TITLE": d["title"], "BITS": str(d["bits"]), "ALPHABET": d["alphabet"],
            "PADDED": java_bool(d["padded"]), "CASE_SENSITIVE": java_bool(d["sensitive"]),
            "VECTOR_ROWS": java_rows(d["vectors"]), "BAD_TEXT": d["bad_text"],
            "BAD_POSITION": str(d["bad_position"]), "TRUNCATED": d["truncated"]})
    elif family == "convert":
        imports, lines, samples = [], [], []
        for name in d["contributors"]:
            other = next(m for m in modules if m.name == name)
            o = data_of(other)
            if other.family == "units":
                imports.append("import %s.%s;" % (other.package, o["cls"]))
                lines.append('        registry.register("%s", %s::parse);' % (other.variant, o["cls"]))
                samples.append((other.variant, "2.5 " + o["units"][-1][1]))
            else:
                imports.append("import %s.%sCodec;" % (other.package, o["cls"]))
                lines.append('        registry.register("%s", %sCodec::decode);' % (other.variant, o["cls"]))
                samples.append((other.variant, o["vectors"][6][1]))
        v.update({"CONVERTER_IMPORTS": "\n".join(sorted(imports)), "CONVERTER_LINES": "\n".join(lines),
                  "CONVERTER_SAMPLES": java_rows(samples)})
    elif family in ("crc", "frame"):
        v.update({
            "Name": d["cls"], "TITLE": d["title"], "WIDTH": str(d["width"]), "POLY": "0x%X" % d["poly"],
            "INIT": "0x%X" % d["init"], "REFIN": java_bool(d["refin"]), "REFOUT": java_bool(d["refout"]),
            "XOROUT": "0x%X" % d["xorout"], "CHECK": "0x%X" % d["check"], "CHECK_EMPTY": "0x%X" % d["check_empty"],
            "CHECK_TEXT": "0x%X" % d["check_text"], "TRAILER": str(d["trailer"]),
            "MAX_PAYLOAD": str(d["max_payload"]), "CRC_PKG": "kestrel.crc." + module.variant})
    elif family in ("hash", "bloom"):
        step = {"xor_mul": "(hash ^ value & 0xFF) * PRIME", "mul_xor": "hash * PRIME ^ value & 0xFF",
                "mul_add": "hash * PRIME + (value & 0xFF)"}[d["step"]]
        v.update({"Name": d["cls"], "TITLE": d["title"], "BITS": str(d["bits"]), "BASIS": "0x%X" % d["basis"],
                  "PRIME": "0x%X" % d["prime"], "MASK": "0xFFFFFFFF" if d["bits"] == 32 else "-1", "STEP": step,
                  "HASH_PKG": "kestrel.hash." + module.variant})
        if family == "hash":
            v.update({"VECTOR_ROWS": java_rows(d["vectors"]), "DISTINCT": str(d["distinct"]),
                      "LEAST": str(d["least"]), "MOST": str(d["most"])})
        else:
            v.update({"SET_BITS": str(d["set_bits"]), "ADDED": str(d["added"]), "MISTAKEN": str(d["mistaken"])})
    elif family in ("random", "sample"):
        v.update({"Name": d["cls"], "TITLE": d["title"], "STATE_BITS": str(d["state_bits"]),
                  "MULTIPLIER": str(d["multiplier"]), "INCREMENT": str(d["increment"]),
                  "MASK": "-1" if d["state_bits"] == 64 else "0x%X" % ((1 << d["state_bits"]) - 1),
                  "SHIFT": str(d["shift"]), "OUT_BITS": str(d["out_bits"]),
                  "RANDOM_PKG": "kestrel.random." + module.variant})
        if family == "random":
            v.update({"FIRST_INTS": ", ".join(map(str, d["first_ints"])),
                      "FIRST_DICE": ", ".join(map(str, d["first_dice"])), "SUM": str(d["sum"]),
                      "PERMUTATION": ", ".join(map(str, d["permutation"]))})
        else:
            v.update({"RESERVOIR": ", ".join("%dL" % value for value in d["reservoir"]),
                      "CHI_RESERVOIR": repr(d["chi_reservoir"]),
                      "WEIGHTED": ", ".join(map(str, d["weighted"]))})
    elif family in ("booking", "report"):
        v.update({"Noun": d["cls"], "noun": d["noun"], "nouns": d["nouns"], "CAPACITY_OF": d["capacity_of"],
                  "SLOT": str(d["slot"]), "A": d["names"][0], "B": d["names"][1], "C": d["names"][2],
                  "BOOKING_PKG": "kestrel.booking." + module.variant, "REPORT_UNIT": d["report"][0],
                  "REPORT_SYMBOL": d["report"][1], "REPORT_DECIMALS": str(d["report"][2])})
    elif family == "alloc":
        v.update({"Kind": d["cls"], "things": d["things"], "FIRST": str(d["first"]), "LIMIT": str(d["limit"]),
                  "ALIGNMENT": str(d["alignment"])})
    return v


def fill(text, values):
    for key, value in values.items():
        text = text.replace("@@" + key + "@@", value)
    assert "@@" not in text, text[text.index("@@"):][:60]
    return text


BUG = "adjacent"

# What the tests of the modules downstream of the window bug expect: the answers the fault gives, which the
# reference fix corrects with the fault.
STALE = {
    "java": {
        "CALENDAR_WINDOW": '\n        assertEquals(%d, calendar.free("room", Range.of(570, 750)).totalLength());',
        "PLANNER_WINDOW": '\n        assertEquals(%d, planner.earliestSlot(\n                new SlotRequest('
                          'List.of("projector", "alice"), 20, Range.of(600, 1080))).orElseThrow().start());',
    },
    "rust": {
        "CALENDAR_WINDOW": '\n    assert_eq!(%d, calendar.free("room", Range::of(570, 750)).total_length());',
        "PLANNER_WINDOW": '\n    assert_eq!(\n        %d,\n        planner.earliest_slot(&SlotRequest::new('
                          '&["projector", "alice"], 20, Range::of(600, 1080))).unwrap().start()\n    );',
    },
}


def faults(language, fixed):
    """The values of the placeholders that hold a bug: of the bug that is asked for, the fault or its fix."""
    adjacent = fixed or BUG != "adjacent"
    window = fixed or BUG != "window"
    upper, lower = (("Bounds.upper(ends, window.start())", "Bounds.lower(starts, window.start())") if language == "java"
                    else ("bounds::upper(&self.ends, window.start())", "bounds::lower(&self.starts, window.start())"))
    values = {
        "ADD_BOUND": "upper" if adjacent else "lower",
        "UNION_COMPARE": "<=" if adjacent else "<",
        "COMPLEMENT_FROM": upper if window else lower,
        "CALENDAR_WINDOW": "",
        "PLANNER_WINDOW": "",
    }
    if BUG == "window":
        values["CALENDAR_WINDOW"] = STALE[language]["CALENDAR_WINDOW"] % (120 if fixed else 150)
        values["PLANNER_WINDOW"] = STALE[language]["PLANNER_WINDOW"] % (660 if fixed else 600)
    return values


def hidden_folder():
    return "hidden" if BUG == "adjacent" else "hidden-" + BUG


def java_sources(module, modules, fixed):
    """The Java files of a module: (main or test, path below the source root, text)."""
    values = java_values(module, modules)
    values.update(faults("java", fixed))
    files = []
    for half in ("main", "test"):
        folder = os.path.join(TEMPLATES, "java", module.family, half)
        package = module.package + (".test" if half == "test" else "")
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as file:
                text = fill(file.read(), values)
            files.append((half, package.replace(".", "/") + "/" + fill(name, values), text))
    return files


def hidden_java():
    """The hidden tests: (module, path below the test source root, text)."""
    files = []
    for module in ("rangeset", "planner"):
        folder = os.path.join(HERE, "task", hidden_folder(), "java", module)
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as file:
                files.append((module, "kestrel/%s/test/%s" % (module, name), file.read()))
    return files


# ---------------------------------------------------------------------------------------------------------------
# Maven: a reactor with one pom per module; K=1 is one pom.
# ---------------------------------------------------------------------------------------------------------------

POM_HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
"""

POM_SHARED = """
  <properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>%s</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <pluginManagement>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-clean-plugin</artifactId>
          <version>3.5.0</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-resources-plugin</artifactId>
          <version>3.4.0</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-compiler-plugin</artifactId>
          <version>3.15.0</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <version>3.6.0</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-jar-plugin</artifactId>
          <version>3.5.0</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-install-plugin</artifactId>
          <version>3.1.4</version>
        </plugin>
      </plugins>
    </pluginManagement>
  </build>
</project>
""" % JUNIT


def emit_maven(k, out, fixed, hidden):
    modules = catalogue(k)
    files = {}
    if k == 1:
        files["pom.xml"] = (POM_HEAD + """
  <groupId>io.kestrel</groupId>
  <artifactId>kestrel</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>
  <name>Kestrel</name>
""" + POM_SHARED)
    else:
        files["pom.xml"] = (POM_HEAD + """
  <groupId>io.kestrel</groupId>
  <artifactId>kestrel-parent</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <name>Kestrel</name>

  <modules>
""" + "".join("    <module>%s</module>\n" % m.name for m in modules) + "  </modules>\n" + POM_SHARED)
    for module in modules:
        root = "" if k == 1 else module.name + "/"
        if k != 1:
            files[root + "pom.xml"] = (POM_HEAD + """
  <parent>
    <groupId>io.kestrel</groupId>
    <artifactId>kestrel-parent</artifactId>
    <version>1.0.0</version>
  </parent>

  <artifactId>kestrel-%s</artifactId>
""" % module.name + ("""
  <dependencies>
""" + "".join("""    <dependency>
      <groupId>io.kestrel</groupId>
      <artifactId>kestrel-%s</artifactId>
      <version>${project.version}</version>
    </dependency>
""" % name for name in module.requires) + "  </dependencies>\n" if module.requires else "") + "</project>\n")
        for half, path, text in java_sources(module, modules, fixed):
            files["%ssrc/%s/java/%s" % (root, half, path)] = text
    write(out, files)
    if hidden:
        write(hidden, {("" if k == 1 else module + "/") + "src/test/java/" + path: text
                       for module, path, text in hidden_java()})


# ---------------------------------------------------------------------------------------------------------------
# Jenesis: a module-info.java per module, and one per module for its tests; K=1 is one module and its tests.
# ---------------------------------------------------------------------------------------------------------------

def module_info(name, requires, exports, test_of=None, pins=""):
    lines = ["/**", " * @jenesis.release 25"]
    if test_of:
        lines.append(" * @jenesis.test " + test_of)
    lines += [" */", "module %s {" % name]
    lines += ["    requires %s;" % r for r in requires]
    lines += ["    exports %s;" % e for e in exports]
    return "\n".join(lines) + "\n}\n"


def emit_jenesis(k, out, fixed, hidden):
    modules = catalogue(k)
    files = {}
    by_name = {m.name: m for m in modules}
    if k == 1:
        files["kestrel/module-info.java"] = module_info("kestrel", [], [m.package for m in modules])
        files["kestrel-test/module-info.java"] = module_info(
            "kestrel.test", ["kestrel", "org.junit.jupiter"], [], test_of="kestrel")
    for module in modules:
        main, test = ("kestrel/", "kestrel-test/") if k == 1 else (module.name + "/", module.name + "-test/")
        if k != 1:
            files[main + "module-info.java"] = module_info(
                module.package, ["transitive " + by_name[r].package for r in module.requires], [module.package])
            files[test + "module-info.java"] = module_info(
                module.package + ".test", [module.package, "org.junit.jupiter"], [], test_of=module.package)
        for half, path, text in java_sources(module, modules, fixed):
            files[(main if half == "main" else test) + path] = text
    write(out, files)
    if hidden:
        write(hidden, {("kestrel-test/" if k == 1 else module + "-test/") + path: text
                       for module, path, text in hidden_java()})


def emit_cargo(k, out, fixed, hidden):
    import generate
    import rust
    generate.BUG = BUG
    rust.emit(k, out, fixed, hidden)


def write(out, files):
    for path, text in sorted(files.items()):
        target = os.path.join(out, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)


def main(arguments):
    global BUG
    fixed = "--fixed" in arguments
    hidden = None
    if "--bug" in arguments:
        at = arguments.index("--bug")
        BUG = arguments[at + 1]
        del arguments[at:at + 2]
        if BUG not in ("adjacent", "window"):
            sys.exit(__doc__)
    if "--hidden" in arguments:
        at = arguments.index("--hidden")
        hidden = arguments[at + 1]
        del arguments[at:at + 2]
    arguments = [a for a in arguments if a != "--fixed"]
    if len(arguments) != 3 or arguments[0] not in ("maven", "jenesis", "cargo") or int(arguments[1]) not in SIZES:
        sys.exit(__doc__)
    tool, k, out = arguments[0], int(arguments[1]), arguments[2]
    if os.path.exists(out) and os.listdir(out):
        sys.exit("The folder %s is not empty" % out)
    {"maven": emit_maven, "jenesis": emit_jenesis, "cargo": emit_cargo}[tool](k, out, fixed, hidden)


if __name__ == "__main__":
    main(sys.argv[1:])
