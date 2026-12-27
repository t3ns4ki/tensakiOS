#!/usr/bin/env bash
iso_name=tensakiOS
iso_version=0.6-beta
iso_label=TENSAKI_06B
iso_publisher=tensakiOS
iso_application="tensakiOS 0.6 Beta"
arch=x86_64
install_dir=tensakios
bootmodes=(bios.syslinux uefi.grub)
pacman_conf=pacman.conf
airootfs_image_type=squashfs
airootfs_image_tool_options=(-comp zstd -Xcompression-level 6 -b 1M -processors 1 -mem 192M)
file_permissions=(
    ["/usr/local/bin/tensaki-prepare"]="0:0:755"
    ["/usr/local/bin/tensaki-gnome-live"]="0:0:755"
    ["/usr/local/bin/tensaki-live-tools"]="0:0:755"
    ["/usr/local/bin/tensaki-trust"]="0:0:755"
    ["/usr/local/bin/tensaki-live-init"]="0:0:755"
    ["/usr/local/bin/tensaki-live-session"]="0:0:755"
    ["/usr/local/bin/tensaki-install"]="0:0:755"
)
