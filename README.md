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
└─ README.md
```

## 工作流做了什么

1. 释放磁盘空间，构建目录放在 `/mnt/build`（GitHub 托管 runner 只有 `/mnt` 空间足够 ~70GB）
2. 安装编译依赖（逐包检查可用性，缺失的自动跳过）
3. 浅克隆源码 `openwrt-24.10-6.6`
4. `feeds update -a` / `feeds install -a`（带重试）
5. 写入 `configs/xdr6086.config` → `make defconfig`，并校验只选中了 XDR6086
6. 缓存 `dl/` 目录，`make download` 预下载
7. `make -j$(nproc) V=s` 编译（日志写入 `build.log`，失败时输出末尾 150 行）
8. 收集 `bin/targets` 下所有含 `xdr6086` 的产物 + `config.buildinfo` + `sha256sums.txt`
9. 上传 artifact（保留 30 天）并发布 GitHub Release（免登录直接下载）
10. 失败时上传 `build-log-tail.txt` 方便排查

首次全量编译约需 2–4 小时（4 核 runner），之后有 `dl` 缓存会快一些。工作流超时设为 350 分钟。

## 产物说明

编译完成后 Release / artifact 中应有：

| 文件 | 用途 |
|---|---|
| `immortalwrt-mediatek-filogic-tplink_tl-xdr6086-squashfs-sysupgrade.bin` | 系统升级镜像（约 18.7 MB），在 ImmortalWrt / initramfs 环境下 `sysupgrade` 使用 |
| `immortalwrt-mediatek-filogic-tplink_tl-xdr6086-initramfs-kernel.bin` | 内存启动镜像（约 17 MB），首次刷入时通过 U-Boot TFTP 引导进入临时系统，再执行 `sysupgrade` 写入 NAND |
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
