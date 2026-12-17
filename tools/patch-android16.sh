#!/bin/bash
#
# Copyright (C) 2026 The LineageOS Project
#
# SPDX-License-Identifier: Apache-2.0
#
# Android 16 (LineageOS 23.2) has no linker shims (TARGET_LD_SHIM_LIBS) and
# always isolates vendor processes from the system libraries: a prebuilt
# library that needs a symbol the platform no longer has must name the
# library that provides it. This script writes those DT_NEEDED entries.
# Run it from the top of the Android tree; it can be run again.
#
#   libril-qc-qmi-1.so (vendor/oppo/msm8974-common, left as it is): a copy in
#       proprietary/vendor/lib without libmedia.so (AudioSystem, which a
#       vendor process cannot load) and with libshim_audiosystem.so. The copy
#       wins: martini-vendor.mk lists this tree first.
#   libmmcamera_wavelet_lib.so: libshim_atomic.so for
#       android_atomic_acquire_load, which libcutils no longer exports.
#
# The shims are built from device/nokia/martini/libshims.

set -e

PATCHELF=prebuilts/extract-tools/linux-x86/bin/patchelf-0_9
OPPO=vendor/oppo/msm8974-common/proprietary/vendor/lib
LIB=vendor/nokia/martini/proprietary/vendor/lib
SUMS=vendor/nokia/martini/proprietary/SHA256SUMS

if [ ! -x "$PATCHELF" ] || [ ! -d "$LIB" ] || [ ! -d "$OPPO" ]; then
    echo "Run from the top of the Android tree, with the vendor trees checked out" >&2
    exit 1
fi

needed() {
    readelf -d "$1" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p'
}

update_sum() {
    local rel=vendor/lib/$1
    local sum
    sum=$(sha256sum "$LIB/$1" | cut -d' ' -f1)
    if grep -q "  $rel\$" "$SUMS"; then
        sed -i "s|^[0-9a-f]*  $rel\$|$sum  $rel|" "$SUMS"
    else
        echo "$sum  $rel" >> "$SUMS"
    fi
}

# qcril: always from the untouched copy
cp "$OPPO/libril-qc-qmi-1.so" "$LIB/libril-qc-qmi-1.so"
"$PATCHELF" --remove-needed libmedia.so "$LIB/libril-qc-qmi-1.so"
"$PATCHELF" --add-needed libshim_audiosystem.so "$LIB/libril-qc-qmi-1.so"
update_sum libril-qc-qmi-1.so

if ! needed "$LIB/libmmcamera_wavelet_lib.so" | grep -qx libshim_atomic.so; then
    "$PATCHELF" --add-needed libshim_atomic.so "$LIB/libmmcamera_wavelet_lib.so"
fi
update_sum libmmcamera_wavelet_lib.so

for f in libril-qc-qmi-1.so libmmcamera_wavelet_lib.so; do
    echo "$f: $(needed "$LIB/$f" | tr '\n' ' ')"
done
