"""Explicit, bounded local storage for synthetic movement recipes."""
import json
from pathlib import Path

from anything_plays.atomic_storage import write_json_atomically
from anything_plays.movement_recipes import parse_recipe, MAX_RECIPE_CHARS

FORMAT = "anything-plays-movement-recipes"
VERSION = 1
MAX_RECIPES = 24
MAX_LIBRARY_BYTES = 256 * 1024


def validate_name(name):
    if type(name) is not str:
        raise ValueError("Enter a recipe name.")
    name = name.strip()
    if not 1 <= len(name) <= 48 or not name.isprintable():
        raise ValueError("Use 1–48 printable characters for the name.")
    return name


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key in recipe library.")
        result[key] = value
    return result


def canonical_recipe(text):
    """Store only validated numeric positions and repeat counts."""
    rows = parse_recipe(text)
    groups = []
    for _, points in rows:
        if groups and groups[-1][0] == points:
            groups[-1][1] += 1
        else:
            groups.append([points, 1])
    def encode(point):
        return "-" if point is None else ",".join(repr(v) for v in point)
    value = "\n".join(f"{encode(a)} | {encode(b)} | {count}"
                      for (a, b), count in groups)
    if len(value) > MAX_RECIPE_CHARS:
        raise ValueError("Canonical recipe exceeds its text limit.")
    # Revalidate the encoded representation before storing it.
    parse_recipe(value)
    return value


class MovementRecipeStore:
    """Independent JSON file, with atomic writes and fail-closed reads.

    Like the preset library, this supports sequential edits in one app
    instance, not concurrent writers from multiple app instances.
    """
    def __init__(self, path):
        self.path = Path(path)

    def _read(self):
        try:
            with self.path.open("rb") as stream:
                raw = stream.read(MAX_LIBRARY_BYTES + 1)
        except FileNotFoundError:
            return {}
        if len(raw) > MAX_LIBRARY_BYTES:
            raise ValueError("Recipe library exceeds its size limit.")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
        except (ValueError, RecursionError, TypeError) as exc:
            raise ValueError("Recipe library could not be validated.") from exc
        if (type(data) is not dict or set(data) != {"format", "version", "recipes"}
                or data["format"] != FORMAT or type(data["version"]) is not int
                or data["version"] != VERSION or type(data["recipes"]) is not dict
                or len(data["recipes"]) > MAX_RECIPES):
            raise ValueError("Invalid recipe library format.")
        result = {}
        seen = set()
        for name, text in data["recipes"].items():
            if validate_name(name) != name or name.casefold() in seen:
                raise ValueError("Invalid or duplicate recipe name.")
            seen.add(name.casefold())
            result[name] = canonical_recipe(text)
        return result

    def _write(self, entries):
        doc = {"format": FORMAT, "version": VERSION, "recipes": entries}
        encoded = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if len(encoded) > MAX_LIBRARY_BYTES:
            raise ValueError("Recipe library exceeds its size limit.")
        write_json_atomically(self.path, doc)

    def list(self):
        return tuple(sorted(self._read(), key=lambda name: (name.casefold(), name)))

    def get(self, name):
        try:
            return self._read()[validate_name(name)]
        except KeyError:
            raise ValueError("Recipe no longer exists.") from None

    def save(self, name, text, *, replace=False):
        name = validate_name(name)
        value = canonical_recipe(text)
        entries = self._read()
        existing = next((key for key in entries if key.casefold() == name.casefold()), None)
        if existing is not None:
            if not replace:
                raise ValueError("A recipe with that name already exists.")
            del entries[existing]
        elif len(entries) >= MAX_RECIPES:
            raise ValueError("The library already contains 24 recipes.")
        entries[name] = value
        self._write(entries)
        return name

    def delete(self, name):
        name = validate_name(name)
        entries = self._read()
        if name not in entries:
            raise ValueError("Recipe no longer exists.")
        del entries[name]
        self._write(entries)
