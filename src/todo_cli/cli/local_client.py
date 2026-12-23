"""Pin integrations to the command and profile selected by the user."""

import shutil
import sys
from pathlib import Path

import click

from .. import access


def local_command(ctx: click.Context) -> tuple[bool, Path, list[str]]:
    root = ctx.find_root()
    zen = root.info_name == "todo-zen"
    if zen and (command := access.client.client_command()):
        return True, command[0], command[1]
    name = "todo-zen" if zen else "todo"
    invoked = Path(sys.argv[0])
    # Keep stable installer links and prefer the invoked binary over an older copy on PATH.
    if invoked.stem == name and invoked.is_file():
        binary = invoked.absolute()
    else:
        binary = Path(shutil.which(name) or Path(sys.executable).with_name(name)).absolute()
    args: list[str] = []
    if not zen and root.params.get("config"):
        args.extend(["--config", str(Path(root.params["config"]).expanduser().absolute())])
    return zen, binary, args
