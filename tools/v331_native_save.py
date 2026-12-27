"""Exercise installed mGBA with the matching version's SaveRAM in fresh processes."""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = "32c66632e30570f142aa992791ed44bdb1fad3aa"
PHASES = ("baseline", "upgrade", "rollback", "restart")
# Two independent games and save paths. The user save has a stale adjacent decoy.
CASES = {"gb": ("adjacent", 8192), "gbc": ("user", 32768)}


def cartridge(system):
    from tools.gb_homebrew_fixture import build_gb_probe_rom, ENTRY
    rom = bytearray(build_gb_probe_rom(system))
    rom[0x147:0x14a] = bytes([3, 0, 2 if system == "gb" else 3])  # MBC1 + RAM + battery
    # Enable external RAM. Increment its first byte once, then spin without writes.
    code = bytes.fromhex("F3 3E 0A EA 00 00 21 00 A0 34 18 FE")
    rom[ENTRY:] = code.ljust(len(rom)-ENTRY, b"\0")
    rom[0x14d] = (-sum(rom[0x134:0x14d]) - 25) & 255
    rom[0x14e:0x150] = bytes(2)
    rom[0x14e:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    return bytes(rom)


def expected(system, step):
    # Nonuniform canary across every bank detects truncation or zero filling.
    return bytes([41+step]) + (bytes(range(256)) * (CASES[system][1]//256))[1:]


def require_equal(actual, wanted, context):
    if actual != wanted:
        raise ValueError("Progress mismatch: " + context)


def play(core, title, system, phase):
    from anything_plays import libretro_abi as abi
    from anything_plays.libretro_save import SaveRAM
    from anything_plays.v30_gpl_trial import enable_windows_trial_runtime
    enable_windows_trial_runtime(core.parent)
    lib = C.CDLL(str(core))
    callbacks = {
        "environment": abi.ENV(lambda cmd, data: cmd == 10),  # accept pixel format
        "video_refresh": abi.VIDEO(lambda *_: None),
        "audio_sample": abi.AUDIO(lambda *_: None),
        "audio_sample_batch": abi.AUDIO_BATCH(lambda data, count: count),
        "input_poll": abi.INPUT_POLL(lambda: None),
        "input_state": abi.INPUT_STATE(lambda *_: 0),
    }
    for name, callback in callbacks.items():
        register = getattr(lib, "retro_set_"+name)
        register.argtypes, register.restype = [type(callback)], None
        register(callback)
    for name in ("init", "deinit", "unload_game", "run"):
        fn = getattr(lib, "retro_"+name)
        fn.argtypes, fn.restype = [], None
    lib.retro_load_game.argtypes = [C.POINTER(abi.GameInfo)]
    lib.retro_load_game.restype = C.c_bool
    lib.retro_get_memory_data.argtypes = lib.retro_get_memory_size.argtypes = [C.c_uint]
    lib.retro_get_memory_data.restype = C.c_void_p
    lib.retro_get_memory_size.restype = C.c_size_t
    raw = title.read_bytes()
    buf = C.create_string_buffer(raw)
    info = abi.GameInfo(os.fsencode(title), C.cast(buf, C.c_void_p), len(raw), None)
    origin, size = CASES[system]
    step = PHASES.index(phase)
    lib.retro_init()
    try:
        if not lib.retro_load_game(C.byref(info)):
            raise RuntimeError("mGBA rejected the diagnostic cartridge")
        try:
            pointer = lib.retro_get_memory_data(0)
            if not pointer or lib.retro_get_memory_size(0) != size:
                raise RuntimeError("Unexpected mGBA battery RAM allocation")
            save = SaveRAM(title, lib.retro_get_memory_data, lib.retro_get_memory_size)
            adjacent = title.with_suffix(".sav")
            active = adjacent if origin == "adjacent" else save.fallback_path
            if not active.resolve().is_relative_to(title.parent.resolve()):
                raise RuntimeError("Save escaped the temporary profile")
            decoy = b"D"*size
            if not step:
                active.parent.mkdir(parents=True, exist_ok=True)
                if origin == "user":
                    adjacent.write_bytes(decoy)
                with active.open("xb") as output:
                    output.write(expected(system, 0))
            require_equal(active.read_bytes(), expected(system, step), "prior checkpoint")
            save.restore()
            require_equal(save.path, active, "save location")
            require_equal(C.string_at(pointer, size), expected(system, step), "cold load")
            for _ in range(12):
                lib.retro_run()
            require_equal(C.string_at(pointer, size), expected(system, step+1), "cartridge write")
            if not save.persist() or save.persist():
                raise RuntimeError("Unexpected save checkpoint behavior")
            require_equal(active.read_bytes(), expected(system, step+1), "disk checkpoint")
            if origin == "user":
                require_equal(adjacent.read_bytes(), decoy, "stale adjacent save")
        finally:
            lib.retro_unload_game()
    finally:
        lib.retro_deinit()
    if phase == "upgrade":
        from anything_plays.save_recovery import create_backup, verify_backup
        packet = title.with_suffix(".apsave")
        create_backup(title, system, origin, packet)
        require_equal(verify_backup(packet)["save_sha256"],
                      hashlib.sha256(expected(system, step+1)).hexdigest(), "backup digest")
    print("Verified installed mGBA:", system, origin, phase, size, flush=True)


def child(core, folder, system, phase):
    # Run as python -I -S: the older module must never resolve to the new checkout.
    source = ROOT if phase == "upgrade" else ROOT/"previous-source"
    sys.path.insert(0, str(source))
    from anything_plays import libretro_save
    if Path(libretro_save.__file__).resolve() != source/"anything_plays/libretro_save.py":
        raise RuntimeError("Wrong application save reader")
    folder = Path(folder).resolve()
    if folder != Path.home().resolve() or folder != Path.cwd().resolve():
        raise RuntimeError("Isolated home required")
    play(Path(core), folder/("diagnostic-"+system+"."+system), system, phase)


class NativeSaves:
    def __init__(self, root, target):
        self.target = target
        self.folder = root/"Native Save QA"
        self.folder.mkdir()
        self.steps = []
        self.inventories = {}
        self.hashes = {}
        for source, revision in ((ROOT/"previous-source", PREVIOUS), (ROOT, os.environ["QA_SHA"])):
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                           text=True, timeout=20).strip()
            if head != revision:
                raise ValueError("Incorrect save reader revision")
        for system in CASES:
            (self.folder/("diagnostic-"+system+"."+system)).write_bytes(cartridge(system))

    def check(self, cores, phase):
        from tools.v33_full_native_link import core_files
        from tools.v331_candidate_set import _digest
        if tuple(self.steps+[phase]) != PHASES[:len(self.steps)+1]:
            raise ValueError("Unexpected save test sequence")
        from tools.v331_source_access import installed
        if phase != "restart":
            self.inventories[phase] = installed(cores, self.target)
        if phase == "rollback" and self.inventories["baseline"] != self.inventories[phase]:
            raise ValueError("Prior runtime or notices changed during rollback")
        files = core_files(cores, self.target)
        hashes = {p.name: _digest(p)[1] for p in files}
        if self.hashes and hashes != self.hashes:
            raise ValueError("Installed core bytes changed across the upgrade")
        self.hashes = hashes
        core, = [p for p in files if p.stem == "mgba_libretro"]
        folder = self.folder.resolve()
        env = dict(os.environ, HOME=str(folder), USERPROFILE=str(folder),
                   APPDATA=str(folder/"Roaming"), LOCALAPPDATA=str(folder/"Local"),
                   XDG_CONFIG_HOME=str(folder/"config"), XDG_DATA_HOME=str(folder/"data"))
        for system in CASES:
            subprocess.run([sys.executable, "-I", "-S", str(Path(__file__).resolve()),
                            str(core.resolve()), str(folder), system, phase],
                           check=True, cwd=folder, env=env, timeout=45)
        self.steps.append(phase)

    def finish(self, output, installer_digest):
        if tuple(self.steps) != PHASES:
            raise ValueError("Incomplete native save cycle")
        from tools.v331_source_access import review
        delta = review(self.inventories["baseline"], self.inventories["upgrade"])
        delta.update(target=self.target, source_sha=os.environ["QA_SHA"], installer_sha256=installer_digest)
        with (output/"notice-review.json").open("x", encoding="utf-8") as stream:
            json.dump(delta, stream, indent=2, sort_keys=True)
        print("Changed distribution, notice and runtime entries:",
              {k:len(v) for k,v in delta["changed_since_330"].items()})
        result = dict(format="ap-native-save-v1", target=self.target, previous_sha=PREVIOUS,
                      source_sha=os.environ["QA_SHA"], installer_sha256=installer_digest,
                      cores=self.hashes, phases=self.steps, cases=CASES,
                      frozen_gui_gameplay=False, physical_device_tested=False)
        with (output/"native-save.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)


if __name__ == "__main__":
    child(*sys.argv[1:])
