#!/usr/bin/env python3
"""
Rewrite the TP-Link TL-XDR6086 (mt7986a-tplink-tl-xdr-common.dtsi) SPI-NAND
partition table from the OpenWrt "official" layout (ubi@0x580000, 120M) to the
layout actually used by the U-Boot installed on the device.

Authoritative source: the U-Boot recovery WebUI -> backup -> target list
(U-Boot 2025.07.1-Mediatek, Yushili build, 128 MiB spi-nand0):

    [MTD] bl2        1.00 MiB  @ 0x000000
    [MTD] config   384.00 KiB  @ 0x100000
    [MTD] factory  640.00 KiB  @ 0x160000
    [MTD] reserved   1.00 MiB  @ 0x200000
    [MTD] u-boot-env 512.00 KiB @ 0x300000
    [MTD] fip        1.50 MiB  @ 0x380000
    [MTD] ubi      115.00 MiB  @ 0x500000   (volumes: kernel / rootfs / rootfs_data)

Note: /proc/mtd under CatWrt shows a slightly different split (factory 384K,
reserved 1792K, no u-boot-env) because CatWrt's own DTB declares those
partitions; the U-Boot table above is what the bootloader actually uses and
writes firmware to, so the OpenWrt DTB must match it exactly.

Usage: apply_uboot_layout.py <openwrt_source_dir>
"""
import sys
import pathlib

DTS = "target/linux/mediatek/dts/mt7986a-tplink-tl-xdr-common.dtsi"

OLD_BLOCK = """\t\t\tfactory: partition@160000 {
\t\t\t\tlabel = "factory";
\t\t\t\treg = <0x160000 0x0060000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@1c0000 {
\t\t\t\tlabel = "reserved";
\t\t\t\treg = <0x1c0000 0x01c0000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@380000 {
\t\t\t\tlabel = "fip";
\t\t\t\treg = <0x380000 0x0200000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@580000 {
\t\t\t\tlabel = "ubi";
\t\t\t\treg = <0x580000 0x7800000>;
\t\t\t};
"""

NEW_BLOCK = """\t\t\tfactory: partition@160000 {
\t\t\t\tlabel = "factory";
\t\t\t\treg = <0x160000 0x00a0000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@200000 {
\t\t\t\tlabel = "reserved";
\t\t\t\treg = <0x200000 0x0100000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@300000 {
\t\t\t\tlabel = "u-boot-env";
\t\t\t\treg = <0x300000 0x0080000>;
\t\t\t};

\t\t\tpartition@380000 {
\t\t\t\tlabel = "fip";
\t\t\t\treg = <0x380000 0x0180000>;
\t\t\t\tread-only;
\t\t\t};

\t\t\tpartition@500000 {
\t\t\t\tlabel = "ubi";
\t\t\t\treg = <0x500000 0x7300000>;
\t\t\t};
"""

# sanity: the new table must tile 0x160000..0x7800000 (120 MiB) without gaps
EXPECTED = [
    ("factory", 0x160000, 0x00A0000),
    ("reserved", 0x200000, 0x0100000),
    ("u-boot-env", 0x300000, 0x0080000),
    ("fip", 0x380000, 0x0180000),
    ("ubi", 0x500000, 0x7300000),
]
_off = 0x160000
for _label, _start, _size in EXPECTED:
    assert _start == _off, (_label, hex(_start), hex(_off))
    _off += _size
assert _off == 0x7800000, hex(_off)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: apply_uboot_layout.py <openwrt_source_dir>")
    path = pathlib.Path(sys.argv[1]) / DTS
    if not path.is_file():
        sys.exit(f"dts not found: {path}")

    # read/write as bytes so line endings (LF) are preserved on every host OS
    text = path.read_bytes().decode("utf-8")
    if "\r\n" in text:
        sys.exit(f"unexpected CRLF line endings in {path}")

    if NEW_BLOCK in text:
        print("layout already patched (U-Boot table: factory 640K, reserved 1M, "
              "u-boot-env 512K, fip 1.5M, ubi@0x500000 115M), nothing to do")
        return

    if OLD_BLOCK not in text:
        sys.exit("unexpected dts content: partition block (factory/reserved/fip/ubi) "
                 "does not match the expected fork layout")

    text = text.replace(OLD_BLOCK, NEW_BLOCK, 1)

    for marker in (
        'label = "u-boot-env";',
        "reg = <0x160000 0x00a0000>;",
        "reg = <0x200000 0x0100000>;",
        "reg = <0x300000 0x0080000>;",
        "reg = <0x380000 0x0180000>;",
        "reg = <0x500000 0x7300000>;",
    ):
        assert marker in text, marker

    path.write_bytes(text.encode("utf-8"))
    print(f"patched {path} -> U-Boot layout (factory 640K, reserved 1M, u-boot-env 512K, "
          "fip@0x380000 1.5M, ubi@0x500000 115M)")


if __name__ == "__main__":
    main()
