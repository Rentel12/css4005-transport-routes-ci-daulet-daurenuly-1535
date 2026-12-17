"""Run kubectl with a resolved executable and argument arrays (never a shell)."""

import shutil
import subprocess


def run_kubectl(*arguments: str, input_text: str | None = None, check: bool = True, capture_output: bool = False):
    kubectl = shutil.which("kubectl")
    if kubectl is None:
        raise FileNotFoundError("kubectl is required and must be available on PATH")
    return subprocess.run(  # noqa: S603
        [kubectl, *arguments],
        input=input_text,
        text=True,
        check=check,
        capture_output=capture_output,
    )
