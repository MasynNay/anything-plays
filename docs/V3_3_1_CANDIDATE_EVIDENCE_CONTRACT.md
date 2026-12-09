# 3.3.1 private candidate evidence contract (stage 1)

The previous 3.3.0 publication authorization and installer workflows are historical, not valid for 3.3.1. The new independent preflight contract reserves a **3.3.1-qa** identity, separate **anything-plays-331-candidate** namespace and version-correct names for Linux x64, Windows x64, macOS ARM64 and macOS Intel. These are proposed package identities; they are not yet wired into the build system. This tool does not produce receipts or installers.

Before retaining a future candidate set, supply one directory per target containing the exact proposed installer and candidate-receipt.json, using the strict schema in tools/v331_candidate_set.py. Run:

    python -m tools.v331_candidate_set --root candidate-evidence --source-sha FULL_40_CHARACTER_COMMIT

The preflight independently hashes installer bytes, validates exact source, filename, version, declared identity and 11-core/18-profile scope, rejects extras, linked files, malformed receipts, tampered bytes and approval claims. Passing only means receipts and bytes agree; it does not authenticate receipts, prove embedded identity, native links, installation or any physical testing.

## Remaining release implementation

1. Wire the new isolated channel and all package builders/storage roots; prove private builds cannot touch 3.3.0 preferences, saves, managed cores or system files.
2. Exact SHA-pinned four-target builds and extracted frozen identity checks; verify native core provenance/ABI and dependency notices against reviewed original assets. Generate authenticated CI receipts on the actual runners.
3. Private installed GUI smoke plus disposable-home upgrade/rollback from published 3.3.0; verify saves and preferences with synthetic fixtures.
4. Require physical device, GameCube A/V, OBS and long-session checks and independent component-rights/source/notice review. Explicit owner authorization remains required for a public publication workflow. Never rename an old QA artifact as a new version.

## Future release engineering ideas

- A local release evidence dashboard showing verified versus missing gates per exact source SHA.
- A reproducibility and rollback drill using disposable synthetic user profiles and save files.
- Separate native artifact provenance attestations from manual hardware reports; no private user identifiers.

No current public or previous installer is modified. The verifier is a first step, not a candidate build or public-release gate by itself.
