"""Install the OpenMaus preview gate and optional automatic buyer-question review."""

import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
# The two unmodified helper versions shipped with the fixed-panel integration.
PREVIOUS_HELPERS = {
    "buyer-audit-worker.mjs": "bb5c965deb90044b64ad6b136a5bb222f1485aa00e760c70e1b0b46708b67e3a",
    "buyer-reviewer.mjs": "d347084e95c3dede583468d8a8dceeaf25d17cf132fbfe67caf3e123d3636120",
}


def install(site: Path, geo_audit: Path | None = None) -> None:
    if not (site / "server.mjs").is_file() or not (site / "runtime.mjs").is_file():
        raise ValueError("Select the site-agent directory containing server.mjs and runtime.mjs")
    git = ["git", "-c", "apply.whitespace=nowarn", "apply"]
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(site.parent)}

    def apply(patch: str, *options: str, check: bool = True):
        return subprocess.run(
            [*git, *options, "-"], cwd=site, env=env, capture_output=True, check=check,
            input=(PACKAGE / patch).read_bytes().replace(b"\r\n", b"\n"),
        )

    def present(patch: str) -> bool:
        return apply(patch, "--reverse", "--check", check=False).returncode == 0

    discovery = present("open-review.patch")
    loop = discovery or present("buyer-loop.patch")
    files = {site / "release-audit.mjs": PACKAGE / "release-audit.mjs"}
    if geo_audit is not None:
        for name in ("buyer-audit-worker.mjs", "buyer-audit-main.mjs", "buyer-reviewer.mjs"):
            files[site / name] = PACKAGE / name
        for name in ("SKILL.md", "references/buyer-questions.md"):
            files[site / "skills" / "geo-audit" / name] = geo_audit / name
    contents = {dest: src.read_bytes() for dest, src in files.items()}
    pending = {}
    for dest, content in contents.items():
        if dest.exists():
            installed = dest.read_bytes().replace(b"\r\n", b"\n")
            if installed == content.replace(b"\r\n", b"\n"):
                continue
            if hashlib.sha256(installed).hexdigest() != PREVIOUS_HELPERS.get(dest.name):
                raise ValueError(f"An independently modified file already exists: {dest}")
        pending[dest] = content
    original_needed = not loop and not present("openmaus.patch")
    if original_needed:
        apply("openmaus.patch", "--check")
    for dest, content in pending.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
            out.write(content)
        try:
            os.replace(out.name, dest)
        finally:
            Path(out.name).unlink(missing_ok=True)
    if original_needed:
        apply("openmaus.patch")
    if geo_audit is not None and not loop:
        apply("buyer-loop.patch", "--check")
        apply("buyer-loop.patch")
    if geo_audit is not None and not discovery:
        apply("open-review.patch", "--check")
        apply("open-review.patch")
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
