"""Portable, console-independent synthetic movement recipes.

Only generated positions and repeat counts are exchanged. No saved recipe
names, profiles, camera data, paths, or device settings are included.
"""
import json
import os
from pathlib import Path

from anything_plays.movement_recipe_store import canonical_recipe
from anything_plays.movement_recipes import parse_recipe

FORMAT = "anything-plays-movement-recipe"
VERSION = 1
MAX_BYTES = 16 * 1024
EXTENSION = ".aprecipe.json"


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key in portable recipe.")
        result[key] = value
    return result


def encode_recipe(text):
    document = {"format": FORMAT, "version": VERSION,
                "recipe": canonical_recipe(text)}
    data = (json.dumps(document, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("Portable recipe exceeds its file size limit.")
    return data


def decode_recipe(data):
    if type(data) is not bytes or len(data) > MAX_BYTES:
        raise ValueError("Portable recipe exceeds its file size limit.")
    try:
        document = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError, TypeError) as exc:
        raise ValueError("Portable recipe could not be validated.") from exc
    if (type(document) is not dict or set(document) != {"format", "version", "recipe"}
            or document["format"] != FORMAT or type(document["version"]) is not int
            or document["version"] != VERSION or type(document["recipe"]) is not str):
        raise ValueError("Unsupported portable recipe format.")
    return canonical_recipe(document["recipe"])


def read_recipe(path):
    with Path(path).open("rb") as stream:
        return decode_recipe(stream.read(MAX_BYTES + 1))


def recipe_summary(text):
    rows = parse_recipe(text)
    return (len(rows), sum(p[0] is not None for _, p in rows),
            sum(p[1] is not None for _, p in rows))


def export_recipe(path, text):
    """Create a new exchange file only; existing files are never replaced.

    An exclusive open prevents races with another creator. Failed writes
    are cleaned up when possible; the file is not a local library backup.
    """
    data = encode_recipe(text)
    target = Path(path)
    if not target.name.casefold().endswith(EXTENSION):
        raise ValueError("Choose a filename ending in .aprecipe.json.")
    created = False
    try:
        with target.open("xb") as stream:
            created = True
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if created:
            try:
                target.unlink()
            except OSError:
                pass
        raise
