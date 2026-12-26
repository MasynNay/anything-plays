"""Produce reviewed, channel-specific identity embedded by frozen 3.1 builds.

Only use the isolated non-public mGBA build mode. Selecting an exact
3.1.0 final-candidate identity never grants redistribution permission.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from anything_plays.build_identity import make_identity


def choose_channel(env):
    preview = env.get("AP_V31_PREVIEW") == "1"
    candidate = env.get("AP_V31_RC") == "1"
    candidate2 = env.get("AP_V31_RC2") == "1"
    final_candidate = env.get("AP_V31_FINAL_CANDIDATE") == "1"
    v311_candidate = env.get("AP_V311_CANDIDATE") == "1"
    v311_stable_candidate = env.get("AP_V311_STABLE_CANDIDATE") == "1"
    v32_preview = env.get("AP_V32_PREVIEW_BUILD") == "1"
    v32_upgrade = env.get("AP_V32_STABLE_CANDIDATE") == "1"
    v33_candidate = env.get("AP_V33_CANDIDATE") == "1"
    v33_stable = env.get("AP_V33_STABLE_CANDIDATE") == "1"
    v331_candidate = env.get("AP_V331_CANDIDATE") == "1"
    v331_stable = env.get("AP_V331_STABLE_CANDIDATE") == "1"
    if sum((preview, candidate, candidate2, final_candidate,
            v311_candidate, v311_stable_candidate, v32_preview,
            v32_upgrade, v33_candidate, v33_stable, v331_candidate, v331_stable)) != 1:
        raise ValueError("Select exactly one approved private build channel")
    if env.get("AP_V30_MINIMAL_CORE_BUILD") != "1":
        raise ValueError("Only isolated mGBA source-build stage allowed")
    for forbidden in (
        "AP_RELEASE_BUILD", "AP_V30_APPROVED_RELEASE",
        "AP_V30_STABLE_CANDIDATE", "AP_V30_TEST_CORES",
        "AP_V30_GPL_TRIAL", "AP_V30_TIA_TRIAL",
    ):
        if env.get(forbidden) == "1":
            raise ValueError("3.1 candidate cannot use release/native approval flags")
    if v331_stable:
        windows = (env.get("RUNNER_OS") == "Windows"
                   and env.get("RUNNER_ARCH") == "X64"
                   and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
                   and env.get("AP_V331_INNO_QA") == "1"
                   and env.get("GITHUB_EVENT_NAME") == "pull_request"
                   and env.get("GITHUB_REPOSITORY") == "MasynNay/anything-plays"
                   and env.get("GITHUB_HEAD_REF") == "feature/v331-windows-inno-rollback")
        linux = env.get("RUNNER_OS") == "Linux" and env.get("AP_V331_INNO_QA") != "1"
        if (env.get("GITHUB_ACTIONS") != "true"
                or not (linux or windows)
                or env.get("AP_V331_UPGRADE_QA") != "1"
                or any(env.get(k) == "1" for k in (
                    "AP_V31_FULL_TEST_CORES", "AP_V21_DEVELOPER_EXTERNAL",
                    "AP_V21_MINIMAL_CORE_BUILD", "AP_V31_NEXT_QA"))):
            raise ValueError("3.3.1 stable identity restricted to disposable upgrade CI")
    return ("v331_stable_candidate" if v331_stable
            else "v331_candidate" if v331_candidate
            else "v33_stable_candidate" if v33_stable
            else "v33_candidate" if v33_candidate
            else "v32_stable_candidate" if v32_upgrade
            else "v32_preview" if v32_preview
            else "v311_stable_candidate" if v311_stable_candidate
            else "v311_candidate" if v311_candidate
            else "final_candidate" if final_candidate else "rc2" if candidate2
            else "rc1" if candidate else "preview1")


def write_identity(destination, environ=None):
    env = os.environ if environ is None else environ
    identity = make_identity(choose_channel(env))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")
    return identity


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    value = write_identity(args.output)
    print("Frozen 3.1 identity", value["channel"],
          value["settings_namespace"], "(public release not approved)")


if __name__ == "__main__":
    main()
