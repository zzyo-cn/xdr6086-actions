#!/usr/bin/env python3
"""
Rewrite the TP-Link TL-XDR6086 (mt7986a-tplink-tl-xdr-common.dtsi) SPI-NAND
partition table from the OpenWrt/TP "official" layout to the OEM / hanwckf
bl-mt798x "115M" layout used by the 暗云 (aiamadeus) / 不死 U-Boot.

Official OpenWrt layout (what the fork ships):
    bl2 0x0 1M | config 0x100000 384k | factory 0x160000 384k |
    reserved 0x1c0000 1792k | fip 0x380000 2M | ubi 0x580000 120M

hanwckf / OEM layout (what the 暗云 U-Boot expects):
    bl2 0x0 1M | config 0x100000 384k | factory 0x160000 640k |
    reserved 0x200000 1024k | u-boot-env 0x300000 512k |
    fip 0x380000 1536k | ubi 0x500000 115M (117760k)

Usage: apply_hanwckf_layout.py <openwrt_source_dir>
"""
import sys
import pathlib

DTS = "target/linux/mediatek/dts/mt7986a-tplink-tl-xdr-common.dtsi"

OLD_FACTORY = "reg = <0x160000 0x0060000>;"
NEW_FACTORY = "reg = <0x160000 0x00a0000>;"

OLD_TAIL = """\t\t\tpartition@1c0000 {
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

NEW_TAIL = """\t\t\tpartition@200000 {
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


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: apply_hanwckf_layout.py <openwrt_source_dir>")
    path = pathlib.Path(sys.argv[1]) / DTS
    if not path.is_file():
        sys.exit(f"dts not found: {path}")

    # read/write as bytes so line endings (LF) are preserved on every host OS
    text = path.read_bytes().decode("utf-8")
    if "\r\n" in text:
        sys.exit(f"unexpected CRLF line endings in {path}")
    if "u-boot-env" in text and "0x7300000" in text:
        print("layout already patched (hanwckf 115M), nothing to do")
        return

    # sanity: make sure we are looking at the layout we expect
    for marker in (
        'label = "bl2";',
        "reg = <0x000000 0x0100000>;",
        'label = "config";',
        "reg = <0x100000 0x0060000>;",
        OLD_FACTORY,
        OLD_TAIL,
    ):
        if marker not in text:
            sys.exit(f"unexpected dts content, marker not found:\n{marker}")

    text = text.replace(OLD_FACTORY, NEW_FACTORY, 1)
    text = text.replace(OLD_TAIL, NEW_TAIL, 1)

    # final consistency check
    for marker in (
        "reg = <0x200000 0x0100000>;",
        "reg = <0x300000 0x0080000>;",
        "reg = <0x380000 0x0180000>;",
        "reg = <0x500000 0x7300000>;",
    ):
        assert marker in text, marker

    path.write_bytes(text.encode("utf-8"))
    print(f"patched {path} -> hanwckf/OEM 115M layout (ubi@0x500000, 117760k)")


if __name__ == "__main__":
    main()
