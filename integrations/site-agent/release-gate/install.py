"""Install the OpenMaus preview gate and optional automatic buyer-question review."""

import argparse
import os
import subprocess
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


def install(site: Path, geo_audit: Path | None = None) -> None:
    if not (site / "server.mjs").is_file() or not (site / "runtime.mjs").is_file():
        raise ValueError("Select the site-agent directory containing server.mjs and runtime.mjs")
    git = ["git", "-c", "apply.whitespace=nowarn", "apply"]
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(site.parent)}

    def apply(patch: str, *options: str, check: bool = True):
        return subprocess.run(
            [*git, *options, str(PACKAGE / patch)], cwd=site, env=env,
            capture_output=True, check=check,
        )

    def present(patch: str) -> bool:
        return apply(patch, "--reverse", "--check", check=False).returncode == 0

    loop = present("buyer-loop.patch")
    files = {site / "release-audit.mjs": PACKAGE / "release-audit.mjs"}
    if geo_audit is not None:
        for name in ("buyer-audit-worker.mjs", "buyer-audit-main.mjs", "buyer-reviewer.mjs"):
            files[site / name] = PACKAGE / name
        for name in ("SKILL.md", "references/buyer-questions.md"):
            files[site / "skills" / "geo-audit" / name] = geo_audit / name
    contents = {dest: src.read_bytes() for dest, src in files.items()}
    for dest, content in contents.items():
        if dest.exists() and dest.read_bytes() != content:
            raise ValueError(f"An independently modified file already exists: {dest}")
    original_needed = not loop and not present("openmaus.patch")
    if original_needed:
        apply("openmaus.patch", "--check")
    for dest, content in contents.items():
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(content)
    if original_needed:
        apply("openmaus.patch")
    if geo_audit is not None and not loop:
        apply("buyer-loop.patch", "--check")
        apply("buyer-loop.patch")
    mode = " with automatic repair" if loop or geo_audit else ""
    print("Installed OpenMaus preview audit" + mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_agent", type=Path)
    parser.add_argument(
        "--geo-audit", type=Path, help="geo-agent-mcp/skills/geo-audit with buyer-question review"
    )
    args = parser.parse_args()
    install(args.site_agent.resolve(), args.geo_audit)
