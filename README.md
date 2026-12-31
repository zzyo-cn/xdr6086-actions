# ImmortalWrt XDR6086 GitHub Actions 云编译

用 GitHub Actions 云编译 **TP-Link TL-XDR6086**（MT7986A，mtwifi 闭源驱动）的 ImmortalWrt 固件。

- 源码仓库：<https://github.com/padavanonly/immortalwrt-mt798x-mtwifi>
- 分支：`openwrt-24.10-6.6`（默认分支，已确认包含 `tplink_tl-xdr6086` 设备定义与 DTS）
- 配置来源：仓库自带 `defconfig/mt7986-ax6000.config`，裁剪为**只编译 XDR6086 单设备**（`configs/xdr6086.config`）

## 目录结构

```
xdr6086-actions/
├─ .github/workflows/build-xdr6086.yml   # 云编译工作流
├─ configs/xdr6086.config                # 单设备编译配置（基于官方 defconfig 裁剪）
├─ scripts/apply_hanwckf_layout.py       # 把 DTS 分区表改成暗云/hanwckf U-Boot 的 115M 布局
└─ README.md
```

## 分区布局与 U-Boot 兼容性（重要）

XDR6086 上存在两套互不兼容的 U-Boot / 分区布局，固件必须和机器里的 U-Boot 配套：

| | 暗云 / 不死 U-Boot（hanwckf bl-mt798x，OEM 115M 布局） | 官方 OpenWrt U-Boot（上游 120M 布局） |
|---|---|---|
| bl2 | 0x0，1M | 0x0，1M |
| config | 0x100000，384K | 0x100000，384K |
| factory | 0x160000，640K | 0x160000，384K |
| reserved | 0x200000，1024K | 0x1c0000，1792K |
| u-boot-env | 0x300000，512K | （在 UBI 内） |
| fip | 0x380000，1536K | 0x380000，2M |
| **ubi** | **0x500000，117760K（115M）** | **0x580000，120M** |

- 上游 fork 的 XDR6086 DTS 用的是**官方 OpenWrt 布局**（ubi@0x580000），只能配官方 OpenWrt U-Boot，刷在暗云/不死 U-Boot 上会起不来（内核按 DTB 去 0x580000 找 UBI，而 U-Boot 把系统写在 0x500000）。
- 本工作流在编译前会运行 `scripts/apply_hanwckf_layout.py`，把 `mt7986a-tplink-tl-xdr-common.dtsi` 的分区表改成暗云/hanwckf 的 115M 布局（ubi@0x500000），产物可直接在暗云/不死 U-Boot 的 Web failsafe 里刷入，**不需要动 bootloader**。
- 原厂 TP-Link 固件需要原厂 bootloader 才能启动；换过 U-Boot 后不能直接刷官网固件回原厂，要回原厂需用刷机前备份的 `backup.img` 写回 `mtd0` 再进 TP 恢复模式（详见刷机前备份）。
- 刷机前请确认自己机器里的 U-Boot 类型；若不确定，用 U-Boot Web 页面能否打开（能打开 = 暗云/不死系）来判断。

## 工作流做了什么

1. 释放磁盘空间，构建目录放在 `/mnt/build`（GitHub 托管 runner 只有 `/mnt` 空间足够 ~70GB）
2. 安装编译依赖（逐包检查可用性，缺失的自动跳过）
3. 浅克隆源码 `openwrt-24.10-6.6`
4. 运行 `scripts/apply_hanwckf_layout.py`，把 XDR6086 DTS 分区表改为暗云/不死 U-Boot 的 OEM 115M 布局（ubi@0x500000）
5. `feeds update -a` / `feeds install -a`（带重试）
6. 写入 `configs/xdr6086.config` → `make defconfig`，并校验只选中了 XDR6086
7. 缓存 `dl/` 目录，`make download` 预下载
8. `make -j$(nproc) V=s` 编译（日志写入 `build.log`，失败时输出末尾 150 行）
9. 收集 `bin/targets` 下所有含 `xdr6086` 的产物 + `config.buildinfo` + `sha256sums.txt`
10. 上传 artifact（保留 30 天）并发布 GitHub Release（免登录直接下载）
11. 失败时上传 `build-log-tail.txt` 方便排查

首次全量编译约需 2–4 小时（4 核 runner），之后有 `dl` 缓存会快一些。工作流超时设为 350 分钟。

## 产物说明

编译完成后 Release / artifact 中应有：

| 文件 | 用途 |
|---|---|
| `immortalwrt-mediatek-filogic-tplink_tl-xdr6086-squashfs-sysupgrade.bin` | 系统升级镜像（约 18.7 MB）。在暗云/不死 U-Boot 的 Web failsafe 页面直接上传刷入；已是 ImmortalWrt 时也可 `sysupgrade` |
| `immortalwrt-mediatek-filogic-tplink_tl-xdr6086-initramfs-kernel.bin` | 内存启动镜像（约 17 MB），仅在使用官方 OpenWrt U-Boot + TFTP 恢复流程时才需要，暗云 U-Boot 下一般用不到 |
| `config.buildinfo` | 本次编译实际生效的配置 |
| `sha256sums.txt` | 校验和 |

说明：设备定义里的 `bl31-uboot.fip` 在默认配置下不会构建（未选中 `uboot-mediatek` 的对应变体），XDR6086 常规安装也不需要更换 bootloader，因此产物中只有上面两个镜像。

默认登录：`http://192.168.6.1`，用户 `root`，密码为空。

> 刷机有风险，首次从 TP-Link 原厂固件切换请先确认 XDR6086 的安装方式（原厂 U-Boot 恢复页面 / 串口），并保留原厂固件备份。

## 手动使用步骤（不依赖助手）

1. 在 GitHub 新建一个仓库（建议 public，Actions 分钟数不限），例如 `xdr6086-actions`
2. 把本目录内容推到该仓库 `main` 分支：

```bash
cd xdr6086-actions
git init -b main
git add .
git commit -m "Add XDR6086 GitHub Actions build"
git remote add origin https://github.com/<你的用户名>/xdr6086-actions.git
git push -u origin main
```

3. 推送后 `Build ImmortalWrt for TP-Link XDR6086` 工作流会自动触发；也可在仓库 **Actions** 页面点击 **Run workflow** 手动触发
4. 编译完成后到 **Releases** 页面下载固件

## 自定义

- 想加软件包：编辑 `configs/xdr6086.config`，追加 `CONFIG_PACKAGE_xxx=y`（包名需在 feeds 中存在），推送后自动重新编译
- 想改源码分支：修改 workflow 中 `REPO_BRANCH`
- 想改默认 Wi-Fi/主机名等：在 workflow 里加一步修改 `package/base-files/files/etc/uci-defaults/` 下的脚本或 `config_generate`
