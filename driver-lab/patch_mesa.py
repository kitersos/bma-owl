from pathlib import Path
import difflib
import hashlib
import json
import sys

root=Path(sys.argv[1])
record={}
originals={}
def patch(relative,old,new):
    file=root/relative; before=file.read_text(encoding='utf-8')
    assert before.count(old)==1,relative+' patch anchor changed'
    original=originals.setdefault(relative,before)
    after=before.replace(old,new)
    file.write_text(after,encoding='utf-8')
    record[relative]={'before_sha256':hashlib.sha256(original.encode()).hexdigest(),'after_sha256':hashlib.sha256(after.encode()).hexdigest(),
        'diff':''.join(difflib.unified_diff(original.splitlines(True),after.splitlines(True),fromfile='a/'+relative,tofile='b/'+relative))}

# Same shader compiler workaround as Bones Stable1.2; no relaxed Nightly UBWC changes.
patch('src/freedreno/ir3/ir3_nir.c','      OPT(s, nir_opt_algebraic_distribute_src_mods);\n','')
patch('src/freedreno/vulkan/tu_autotune.cc','#include <string_view>\n',
    '#include <string_view>\n#ifdef BAM_OWL_DUOLITE_PREFER_SYSMEM\n#include <sys/system_properties.h>\n#endif\n')
anchor='''      else if (device->instance->drirc.perf.autotune_algo)
         algo_strv = device->instance->drirc.perf.autotune_algo;
'''
addition='''
#ifdef BAM_OWL_DUOLITE_PREFER_SYSMEM
      /* Only this experiment changes the default, only on the named A610 device.
       * Explicit environment and drirc choices retain priority. Mesa's existing
       * prefer_sysmem retains Mesa's mandatory GMEM safety conditions.
       */
      if (algo_strv.empty() && !algo_str &&
          fd_dev_gpu_id(&device->physical_device->dev_id) == 610) {
         char model[PROP_VALUE_MAX] = {};
         __system_property_get("ro.product.model", model);
         std::string normalized;
         for (unsigned char c : std::string_view(model)) {
            if (c == ' ' || c == '_' || c == '-')
               continue;
            normalized += (c >= 'A' && c <= 'Z') ? (c - 'A' + 'a') : c;
         }
         if (normalized == "retroidpocketduolite") {
            algo_strv = "prefer_sysmem";
            mesa_logi("BAM OWL Duo Lite A610: experimental prefer_sysmem default");
         }
      }
#endif
'''
patch('src/freedreno/vulkan/tu_autotune.cc',anchor,anchor+addition)
out=root.parent/'applied-patches.json'
out.write_text(json.dumps(record,indent=2),encoding='utf-8')
print('Applied Bones Stable shader fix and optional strict Duo Lite/A610 policy',flush=True)
