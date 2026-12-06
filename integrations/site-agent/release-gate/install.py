"""Apply the release review hook to an existing OpenMaus site-agent installation."""

import argparse
import os
import subprocess
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


def install(site: Path) -> None:
    if not (site / "server.mjs").is_file() or not (site / "runtime.mjs").is_file():
        raise ValueError("Select the site-agent directory containing server.mjs and runtime.mjs")
    patch = str(PACKAGE / "openmaus.patch")
    helper = site / "release-audit.mjs"
    content = (PACKAGE / helper.name).read_bytes()
    if helper.exists() and helper.read_bytes() != content:
        raise ValueError("An independently modified release-audit.mjs already exists")
    git = ["git", "-c", "apply.whitespace=nowarn", "apply"]
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(site.parent)}
    installed = (
        subprocess.run(
            [*git, "--reverse", "--check", patch], cwd=site, env=env, capture_output=True
        ).returncode
        == 0
    )
    if not installed:
        subprocess.run([*git, "--check", patch], cwd=site, env=env, check=True)
    if not helper.exists():
        with helper.open("xb") as out:
            out.write(content)
    if not installed:
        subprocess.run([*git, patch], cwd=site, env=env, check=True)
    print("OpenMaus site-agent prepublication audit installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_agent", type=Path)
    install(parser.parse_args().site_agent.resolve())
