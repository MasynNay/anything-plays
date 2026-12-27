"""Run with PYTHONPATH=. python tests/backup_checker_contract.py and Node 22+."""
import base64
import json
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from anything_plays import save_recovery as rec


def b64(data):
    return base64.b64encode(data).decode("ascii")


def encode(header, data):
    return rec.MAGIC + len(header).to_bytes(4,"big") + header + data


def fixtures(folder):
    game = folder / "sample.gb"
    game.write_bytes(b"synthetic example game")
    save = game.with_suffix(".sav")
    save.write_bytes(b"progress")
    backup = folder / "backup.apsave"
    with patch.object(rec, "_paths", return_value={"adjacent": save}), \
            patch.object(rec, "private_candidate_scope", return_value=None):
        rec.create_backup(game, "gb", "adjacent", backup)
    raw = backup.read_bytes()
    header, payload = rec._decode_packet(raw)
    data = [raw,raw[:-1],raw+b"!",raw[:-1]+b"!",raw[:5],b"",b"X"+raw[1:],
            raw[:8]+bytes(4)+raw[12:],raw[:8]+b"\xff"*4+raw[12:]]
    for system in sorted(rec.SUPPORTED):
        data.append(encode(json.dumps(dict(header, system=system)).encode(), payload))
    for override in [dict(scope="private",origin="user"),dict(scope="private"),
                     dict(bytes=8.0),dict(bytes=True),dict(bytes="8"),dict(bytes=0),
                     dict(system="n64"),dict(extra="bad"),dict(system=[]),
                     dict(rom_sha256="A"*64),dict(rom_sha256="a"*63+"\n"),
                     dict(save_sha256="0"*64),dict(scope="bad"),dict(origin=None)]:
        data.append(encode(json.dumps(dict(header,**override)).encode(),payload))
    original = json.dumps(header).encode()
    for bad in [b'{"bytes":8,'+original[1:],br'{"b\u0079tes":8,'+original[1:],
                b'\xef\xbb\xbf'+original,b'\xff',b'[]',original+b"other",
                original.ljust(2049),original.replace(b'"bytes": 8',b'"bytes": 8e0')]:
        data.append(encode(bad,payload))
    cases = []
    for item in data:
        try:
            valid = rec._decode_packet(item)[0]
        except ValueError:
            valid = None
        cases.append([b64(item),valid])
    return dict(game=b64(game.read_bytes()),cases=cases)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(["node","tests/backup_checker_test.cjs"],check=True,timeout=30,
                       input=json.dumps(fixtures(Path(temp))),text=True)
