"""Exact published 3.3.0 baseline and current private shell input checks."""
import json
import os
from pathlib import Path
import re
from anything_plays.build_identity import make_identity
from tools.stage_v32_full_linux import checked_file, sha256
from tools.v331_shell_verify import SHELL_TARGETS, check_flags
from tools.v331_candidate_set import TARGETS, FORMAT, VERSION, CHANNEL, NAMESPACE, _digest, _unique

BASELINES = {
    "linux-x64": ("anything-plays-31_3.3.0_amd64.deb", "a90a5b4f56f0aed2971cea206d862706970a7bb7483b6d4ed0aa92981a5a108e"),
    "windows-x64": ("AnythingPlaysSetup-3.3.0.exe", "b714c2815fa2d77f481ca56522a12c9c06cfb6a157935f39e9a87cb90731caa4"),
    "macos-arm64": ("AnythingPlays-3.3.0-macos-arm64.dmg", "3a12ef38e879c334cab1ecf8cfba8e2cc701b04de90344f0f3aefb09bdf8528e"),
    "macos-x64": ("AnythingPlays-3.3.0-macos-x64.dmg", "fc211d2f464c44157f5034e0490a58ec4debcf4f84a57bb50362d4f6b09c37ca"),
}

def require_private_stage():
    check_flags(os.environ)

def input_gate(target, stable, shell, receipt, source_sha):
    if target not in TARGETS or type(source_sha) is not str or not re.fullmatch(r"[0-9a-f]{40}",source_sha):
        raise ValueError("Exact native target and source SHA required")
    baseline_name, digest=BASELINES[target]
    stable=checked_file(stable,baseline_name)
    shell=checked_file(shell,SHELL_TARGETS[target])
    if sha256(stable)!=digest:
        raise ValueError("Published 3.3.0 baseline bytes differ from pinned SHA256")
    receipt=Path(receipt)
    if (receipt.name!="SHELL-QA-RECEIPT.json" or receipt.is_symlink()
            or not receipt.is_file() or not 0<receipt.stat().st_size<=16384):
        raise ValueError("Invalid shell receipt file")
    expected={"format":"anything-plays-v331-mgba-shell-only","source_sha":source_sha,
              "target":target,"installer_filename":shell.name,"installer_sha256":sha256(shell),
              "identity":make_identity(CHANNEL),"bundled_core_count":1,
              "full_native_candidate":False,"installed_gui_verified":False,
              "physical_hardware_certified":False,"public_release_approved":False}
    actual=json.loads(receipt.read_text("utf-8"),object_pairs_hook=_unique)
    if type(actual) is not dict or actual!=expected or any(type(actual[k]) is not type(v) for k,v in expected.items()):
        raise ValueError("Shell receipt does not match exact target/source/bytes")
    return stable,shell

def write_candidate_receipt(output,target,source_sha):
    """Called after platform assembler verified repacked core bytes and link audit."""
    output=Path(output)
    size,digest=_digest(output/TARGETS[target])
    receipt={"format":FORMAT,"schema_version":1,"target":target,"source_sha":source_sha,
             "version":VERSION,"channel":CHANNEL,"settings_namespace":NAMESPACE,
             "installer_filename":TARGETS[target],"installer_sha256":digest,
             "installer_bytes":size,"native_core_count":11,"console_profile_count":18,
             "public_release_approved":False,"redistribution_approved":False,
             "physical_hardware_certified":False}
    with (output/"candidate-receipt.json").open("x",encoding="utf-8") as f:
        json.dump(receipt,f,indent=2,sort_keys=True)
    return receipt

def verify_linkage(cores,target,output):
    from tools.v33_full_native_link import audit
    report=audit(cores,target)
    if not report["all_core_abi_symbols_loadable"]:
        raise ValueError("One or more staged native libraries failed ABI linkage")
    (Path(output)/"native-link-receipt.json").write_text(json.dumps(report,indent=2),encoding="utf-8")

def verify_notices(original, staged):
    """Verify copied original top-level notices without replacing new runtime inventories."""
    from tools.stage_v32_full_linux import no_links
    no_links(original)
    no_links(staged)
    omitted={"PYTHON_DISTRIBUTIONS.json","THIRD_PARTY_NOTICES.md","THIRD_PARTY_COMPONENTS.md"}
    count=0
    for f in original.iterdir():
        if f.is_file() and f.name not in omitted:
            dest=staged/f.name
            if not dest.is_file() or sha256(dest)!=sha256(f):
                raise ValueError("Original native notice not preserved")
            count+=1
    if not count:
        raise ValueError("No original notice files")
    return count
