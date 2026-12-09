from pathlib import Path
import hashlib
import json
import re
import sys
import zipfile

variant,src,dest,out=sys.argv[1:]
src,dest,out=map(Path,(src,dest,out))
library=dest/'vulkan.bamowl-duolite.so'
report=(dest/'elf-report.txt').read_text(encoding='utf-8')
assert 'AArch64' in report and 'ELF64' in report
# Android's Vulkan HAL exposes HMI, not the desktop ICD entry points.
# This matches the shipped Bones Stable 1.2 and Android's system Vulkan loader.
assert re.search(r'\b[Dd] HMI$', (dest/'exports.txt').read_text(encoding='utf-8'), re.M)
for line in report.splitlines():
    if line.strip().startswith('LOAD '): assert int(line.split()[-1],16)>=16384,line
deps=re.findall(r'Shared library: \[([^\]]+)\]',report)
assert set(deps)=={'libhardware.so','liblog.so','libnativewindow.so','libsync.so','libm.so','libz.so','libdl.so','libc.so'},deps
build_id=re.search(r'Build ID: (\w+)',report).group(1)
description={'Control-X3':'Rebuilt Bones Stable1.2 control, Cortex-X3 tuning.',
    'Duo-A73':'Cortex-A73 host tuning; default Mesa memory selection.',
    'Duo-A73-Sysmem':'Cortex-A73 tuning; prefer_sysmem only on Retroid Pocket Duo Lite / Adreno610 unless explicitly overridden.'}[variant]
metadata=dict(schemaVersion=1,name='BAM OWL Bones DuoLite '+variant,description='EXPERIMENTAL / UNTESTED ON DEVICE. '+description,
    author='Mesa/Bones contributors; BAM OWL experimental rebuild',packageVersion='0.1-lab-'+variant,
    vendor='Mesa',driverVersion='26.3.1',minApi=33,libraryName=library.name)
provenance=dict(variant=variant,source_url='https://archive.mesa3d.org/mesa-26.3.1.tar.xz',
    mesa_sha256='4e4e438eac7b840a9383988cbb7c08dad8041da544b9319fc26d319fa7348961',ndk='29.0.14206865',api=33,
    library_sha256=hashlib.sha256(library.read_bytes()).hexdigest(),build_id=build_id,deps=deps,loader_abi='Android Vulkan HAL / HMI',
    precision_lowered=False,resolution_lowered=False,device_tested=False,FPS_gain_confirmed=False)
target=out/('BAM-OWL-Bones-DuoLite-'+variant+'-0.1.zip')
kit=Path(__file__).parent
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
    archive.write(library,library.name)
    archive.writestr('meta.json',json.dumps(metadata,indent=2))
    archive.writestr('build-info.json',json.dumps(provenance,indent=2))
    archive.write(src/'licenses/MIT','LICENSE-Mesa.txt')
    archive.write(kit/'README.txt','README.txt')
    archive.write(kit/'sources.json','sources.json')
with zipfile.ZipFile(target) as check: assert check.testzip() is None
(dest/'provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
print(target.name,hashlib.sha256(target.read_bytes()).hexdigest(),flush=True)
