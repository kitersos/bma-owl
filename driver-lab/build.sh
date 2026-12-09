#!/usr/bin/env bash
set -euo pipefail
KIT=$(cd "$(dirname "$0")" && pwd)
WORK="$KIT/build-work"
OUT="$KIT/out"
mkdir -p "$WORK" "$OUT"
cd "$WORK"
curl --fail --location --retry 3 -o mesa.tar.xz https://archive.mesa3d.org/mesa-26.3.1.tar.xz
echo '4e4e438eac7b840a9383988cbb7c08dad8041da544b9319fc26d319fa7348961  mesa.tar.xz' | sha256sum --check
curl --fail --location --retry 3 -o ndk.zip https://dl.google.com/android/repository/android-ndk-r29-linux.zip
echo '87e2bb7e9be5d6a1c6cdf5ec40dd4e0c6d07c30b  ndk.zip' | sha1sum --check
unzip -q ndk.zip
tar -xf mesa.tar.xz
SRC="$WORK/mesa-26.3.1"
python3 "$KIT/patch_mesa.py" "$SRC"
TC="$WORK/android-ndk-r29/toolchains/llvm/prebuilt/linux-x86_64/bin"
export PATH="$TC:$PATH"
export CCACHE_DIR="$WORK/ccache"
for variant in Control-X3 Duo-A73 Duo-A73-Sysmem; do
  TUNE=cortex-a73
  EXTRA=""
  if [[ "$variant" == Control-X3 ]]; then TUNE=cortex-x3; fi
  if [[ "$variant" == Duo-A73-Sysmem ]]; then EXTRA=", '-DBAM_OWL_DUOLITE_PREFER_SYSMEM=1'"; fi
  cat > "$WORK/$variant.cross" <<CROSS
[binaries]
ar = '$TC/llvm-ar'
c = ['ccache', '$TC/aarch64-linux-android33-clang']
cpp = ['ccache', '$TC/aarch64-linux-android33-clang++']
c_ld = 'lld'
cpp_ld = 'lld'
strip = '$TC/llvm-strip'
nm = '$TC/llvm-nm'
objcopy = '$TC/llvm-objcopy'
pkg-config = ['env', 'PKG_CONFIG_LIBDIR=$WORK/pkgconfig-empty', '/usr/bin/pkg-config']
[built-in options]
c_args = ['-O3', '-march=armv8-a', '-mtune=$TUNE'$EXTRA]
cpp_args = ['-O3', '-march=armv8-a', '-mtune=$TUNE', '-fno-exceptions', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables', '-Wno-error=c++11-narrowing', '-Wno-c++11-narrowing'$EXTRA]
c_link_args = ['-Wl,-z,max-page-size=16384']
cpp_link_args = ['-static-libstdc++', '-Wl,-z,max-page-size=16384']
[host_machine]
system = 'android'
cpu_family = 'aarch64'
cpu = 'armv8'
endian = 'little'
CROSS
  BUILD="$WORK/build-$variant"
  echo "::group::Configure $variant"
  meson setup "$BUILD" "$SRC" --cross-file "$WORK/$variant.cross" \
    -Dbuildtype=release -Dplatforms=android -Dplatform-sdk-version=33 -Dandroid-stub=true \
    -Dgallium-drivers= -Dvulkan-drivers=freedreno -Dfreedreno-kmds=kgsl \
    -Degl=disabled -Dglx=disabled -Dgles1=disabled -Dgles2=disabled -Dopengl=false \
    -Dllvm=disabled -Dzstd=disabled -Dstrip=true
  echo '::endgroup::'
  echo "::group::Compile $variant"
  ninja -j3 -C "$BUILD" src/freedreno/vulkan/libvulkan_freedreno.so
  echo '::endgroup::'
  DEST="$OUT/$variant"
  mkdir -p "$DEST"
  cp "$BUILD/src/freedreno/vulkan/libvulkan_freedreno.so" "$DEST/vulkan.bamowl-duolite.so"
  patchelf --page-size 16384 --set-soname vulkan.bamowl-duolite.so "$DEST/vulkan.bamowl-duolite.so"
  "$TC/llvm-readelf" --file-header --program-headers --dynamic --notes "$DEST/vulkan.bamowl-duolite.so" > "$DEST/elf-report.txt"
  "$TC/llvm-nm" --dynamic --defined-only "$DEST/vulkan.bamowl-duolite.so" > "$DEST/exports.txt"
  cp "$WORK/$variant.cross" "$DEST/compiler.cross"
  python3 "$KIT/package.py" "$variant" "$SRC" "$DEST" "$OUT"
done
cp "$WORK/applied-patches.json" "$OUT/applied-patches.json"
python3 -m zipfile -c "$OUT/BAM-OWL-DuoLite-build-kit.zip" "$KIT/build.sh" "$KIT/patch_mesa.py" "$KIT/package.py" "$KIT/README.txt" "$KIT/sources.json"
echo 'Experimental driver builds complete. No device performance claim.'
