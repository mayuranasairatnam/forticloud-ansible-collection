#!/usr/bin/env python3
"""
Validate an installed collection without connecting to FortiCloud Organization.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="forticloud-check-") as tmp:
        env = dict(
            os.environ,
            PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""),
            ANSIBLE_HOME=tmp + "/home",
            XDG_CACHE_HOME=tmp + "/cache",
            ANSIBLE_LOCAL_TEMP=tmp + "/tmp",
            ANSIBLE_COLLECTIONS_PATH=tmp + "/collections",
        )

        def run(tool, *args):
            executable = Path(sys.executable).parent / tool
            command = str(executable) if executable.exists() else shutil.which(tool)
            if not command:
                raise SystemExit("Missing executable: " + tool)
            subprocess.run([command, *args], cwd=ROOT, env=env, check=True)

        run("ansible-galaxy", "collection", "build", "--output-path", tmp)
        artifact = next(Path(tmp).glob("netauto-forticloud-*.tar.gz"))
        run(
            "ansible-galaxy",
            "collection",
            "install",
            str(artifact),
            "-p",
            env["ANSIBLE_COLLECTIONS_PATH"],
        )
        modules = [
            "netauto.forticloud." + p.stem
            for p in sorted((ROOT / "plugins/modules").glob("*.py"))
        ]
        # ansible-doc sometimes reports parsing errors on stderr while exiting zero.
        executable = Path(sys.executable).parent / "ansible-doc"
        result = subprocess.run(
            [str(executable), "--json", *modules],
            cwd=ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        import json

        docs = json.loads(result.stdout)
        if set(docs) != set(modules) or any(
            "error" in docs[module] for module in modules
        ):
            raise SystemExit(result.stderr or "Incomplete module documentation")
        print(f"Loaded documentation for all {len(modules)} modules.")
        for playbook in sorted((ROOT / "playbooks").glob("*.yml")):
            if playbook.name == "requirements.yml":
                continue
            run("ansible-playbook", "--syntax-check", "-i", "localhost,", str(playbook))


if __name__ == "__main__":
    main()
