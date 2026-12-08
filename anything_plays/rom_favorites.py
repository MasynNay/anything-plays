"""Explicit local ROM favorites, scoped to the app's preferences directory.

No titles, raw paths, timestamps, ROM bytes, or device information are stored.
The identifiers are deterministic path hashes, not encrypted data; moving
a ROM to a different path requires marking it again. Nothing auto-launches.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from anything_plays.atomic_storage import write_json_atomically
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM

MAX_FAVORITES = 4096
MAX_FILE_BYTES = 512 * 1024
_ID = re.compile(r"[0-9a-f]{64}\Z")


def favorite_id(system, rom):
    if system not in BUTTONS_BY_SYSTEM:
        raise ValueError("Unknown console.")
    path = os.path.normcase(os.path.abspath(os.fspath(rom)))
    return hashlib.sha256(system.encode("ascii")+b"\0"+os.fsencode(path)).hexdigest()


def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate favorites field.")
        result[key]=value
    return result


def _validate(document):
    if (not isinstance(document,dict) or set(document)!={"format","version","favorites"}
            or document["format"]!="anything-plays-rom-favorites"
            or type(document["version"]) is not int or document["version"]!=1
            or not isinstance(document["favorites"],dict)):
        raise ValueError("Invalid favorites format.")
    result={}
    for system,ids in document["favorites"].items():
        if (system not in BUTTONS_BY_SYSTEM or not isinstance(ids,list)
                or any(not isinstance(key,str) or not _ID.fullmatch(key) for key in ids)
                or len(set(ids))!=len(ids)):
            raise ValueError("Invalid favorites entries.")
        if ids:
            result[system]=set(ids)
    if sum(map(len,result.values()))>MAX_FAVORITES:
        raise ValueError("Favorites limit reached.")
    return result


class FavoriteStore:
    def __init__(self,path):
        self.path=Path(path)

    def load(self):
        try:
            info=self.path.lstat()
        except FileNotFoundError:
            return {}
        if not stat.S_ISREG(info.st_mode) or info.st_size>MAX_FILE_BYTES:
            raise ValueError("Favorites file is not a bounded regular file.")
        flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_NOFOLLOW",0)
        with os.fdopen(os.open(self.path,flags),"rb") as stream:
            opened=os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or self.path.is_symlink():
                raise ValueError("Favorites file is not a regular file.")
            data=stream.read(MAX_FILE_BYTES+1)
        if len(data)>MAX_FILE_BYTES:
            raise ValueError("Favorites file is too large.")
        try:
            document=json.loads(data.decode("utf-8"),object_pairs_hook=_unique_object)
        except (UnicodeError,ValueError,RecursionError) as exc:
            raise ValueError("Invalid favorites file.") from exc
        return _validate(document)

    def _save(self,values):
        document={"format":"anything-plays-rom-favorites","version":1,
                  "favorites":{key:sorted(ids) for key,ids in values.items() if ids}}
        _validate(document)
        write_json_atomically(self.path,document)

    def set_favorite(self,system,rom,enabled):
        if type(enabled) is not bool:
            raise ValueError("Invalid favorite selection.")
        key=favorite_id(system,rom)
        values=self.load()  # invalid existing data is never silently replaced
        ids=values.setdefault(system,set())
        if (key in ids)==enabled:
            return set(ids)
        if enabled:
            ids.add(key)
        else:
            ids.discard(key)
        self._save(values)
        return set(ids)

    def clear_console(self,system):
        if system not in BUTTONS_BY_SYSTEM:
            raise ValueError("Unknown console.")
        values=self.load()
        if system in values:
            del values[system]
            self._save(values)
        return set()
