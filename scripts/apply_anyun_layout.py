#!/usr/bin/env python3
"""
Rewrite the TP-Link TL-XDR6086 (mt7986a-tplink-tl-xdr-common.dtsi) SPI-NAND
partition table from the OpenWrt/TP "official" layout to the layout used by
the 暗云 / 不死 U-Boot installed by the XDR608x flash tutorial
(right.com.cn thread-8275955).

Official OpenWrt layout (what the fork ships, ubi@0x580000, 120M):
    bl2 0x0 1M | config 0x100000 384k | factory 0x160000 384k |
    reserved 0x1c0000 1792k | fip 0x380000 2M | ubi 0x580000 120M

暗云 U-Boot layout (observed from /proc/mtd under CatWrt on the device):
    mtd0 bl2      0x00100000 @0x000000
    mtd1 config   0x00060000 @0x100000
    mtd2 factory  0x00060000 @0x160000
    mtd3 reserved 0x001c0000 @0x1c0000
    mtd4 fip      0x00180000 @0x380000   (1.5M)
    mtd5 ubi      0x07300000 @0x500000   (115M, volumes: kernel / rootfs / rootfs_data)

Only fip and ubi differ, so we patch just those two nodes.

Usage: apply_anyun_layout.py <openwrt_source_dir>
"""
import sys
import pathlib

DTS = "target/linux/mediatek/dts/mt7986a-tplink-tl-xdr-common.dtsi"

OLD_FIP = "reg = <0x380000 0x0200000>;"
NEW_FIP = "reg = <0x380000 0x0180000>;"

OLD_UBI = """\t\t\tpartition@580000 {
\t\t\t\tlabel = "ubi";
\t\t\t\treg = <0x580000 0x7800000>;
\t\t\t};
"""

NEW_UBI = """\t\t\tpartition@500000 {
\t\t\t\tlabel = "ubi";
\t\t\t\treg = <0x500000 0x7300000>;
\t\t\t};
"""


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: apply_anyun_layout.py <openwrt_source_dir>")
    path = pathlib.Path(sys.argv[1]) / DTS
    if not path.is_file():
        sys.exit(f"dts not found: {path}")

    # read/write as bytes so line endings (LF) are preserved on every host OS
    text = path.read_bytes().decode("utf-8")
    if "\r\n" in text:
        sys.exit(f"unexpected CRLF line endings in {path}")

    if NEW_UBI in text and NEW_FIP in text:
        print("layout already patched (anyun 115M: fip 1.5M, ubi@0x500000), nothing to do")
        return

    for marker in (
        'label = "bl2";',
        "reg = <0x000000 0x0100000>;",
        'label = "config";',
        "reg = <0x100000 0x0060000>;",
        'label = "factory";',
        "reg = <0x160000 0x0060000>;",
        'label = "reserved";',
        "reg = <0x1c0000 0x01c0000>;",
        OLD_FIP,
        OLD_UBI,
    ):
        if marker not in text:
            sys.exit(f"unexpected dts content, marker not found:\n{marker}")

    text = text.replace(OLD_FIP, NEW_FIP, 1)
    text = text.replace(OLD_UBI, NEW_UBI, 1)

    for marker in (NEW_FIP, "reg = <0x500000 0x7300000>;", 'partition@500000 {'):
        assert marker in text, marker

    path.write_bytes(text.encode("utf-8"))
    print(f"patched {path} -> anyun U-Boot layout (fip@0x380000 1.5M, ubi@0x500000 115M)")


if __name__ == "__main__":
    main()
