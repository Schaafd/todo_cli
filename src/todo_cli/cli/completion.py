"""Shell completion commands for the Todo CLI."""

from pathlib import Path

import click
from click.shell_completion import get_completion_class

SUPPORTED_SHELLS = ("bash", "zsh", "fish")


def create_completion_group(root_command: click.Command) -> click.Group:
    """Create completion commands bound to the root CLI command."""

    def completion_source(shell: str) -> str:
        generator = get_completion_class(shell)
        if generator is None:
            raise click.ClickException(f"No completion generator for {shell}.")
        # Match the final newline in scripts previously generated via click.echo.
        source = generator(root_command, {}, "todo", "_TODO_COMPLETE").source() + "\n"
        if shell == "bash":
            # macOS still ships Bash 3.2, without nosort or compopt.
            source = source.replace("complete -o nosort -F", "complete -F")
            source = source.replace("compopt -o ", "type compopt >/dev/null 2>&1 && compopt -o ")
        return source

    def default_completion_path(shell: str) -> Path:
        home = Path.home()
        if shell == "fish":
            return home / ".config" / "fish" / "completions" / "todo.fish"
        if shell == "zsh":
            return home / ".todo" / "completions" / "zsh" / "_todo"
        return home / ".todo" / "completions" / "todo.bash"

    def check_file(path: Path, source: str) -> bool:
        """Only manage a regular file containing our generated script."""
        if not path.is_symlink():
            if not path.exists():
                return False
            if path.is_file() and path.read_bytes() == source.encode("utf-8"):
                return True
        raise click.ClickException(f"Refusing to change {path}. Keep your file or select a different --path.")

    def write_completion_file(path: Path, source: str) -> bool:
        if check_file(path, source):
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="") as stream:
            stream.write(source)
        return True

    def activation_hint(shell: str, path: Path) -> str:
        display_path = str(path.expanduser())
        if shell == "fish":
            return "Fish will load this file automatically for new shells."
        if shell == "zsh":
            return f"Add this directory to fpath before compinit: {path.parent}"
        return f"Source this file from your shell startup: source {display_path}"

    @click.group()
    def completion():
        """Shell completion commands."""

    @completion.command("show")
    @click.option(
        "--shell",
        type=click.Choice(SUPPORTED_SHELLS),
        required=True,
        help="Shell to generate completion for.",
    )
    def completion_show(shell):
        """Print a shell completion script."""
        click.echo(completion_source(shell), nl=False)

    @completion.command("install")
    @click.option(
        "--shell",
        type=click.Choice(SUPPORTED_SHELLS),
        required=True,
        help="Shell to install completion for.",
    )
    @click.option(
        "--path",
        "install_path",
        type=click.Path(path_type=Path),
        help="Override the completion script path.",
    )
    def completion_install(shell, install_path):
        """Install a shell completion script."""
        path = install_path or default_completion_path(shell)
        changed = write_completion_file(path, completion_source(shell))

        if changed:
            click.echo(f"Installed {shell} completion to {path}")
        else:
            click.echo(f"{shell} completion already up to date at {path}")

        click.echo(activation_hint(shell, path))

    @completion.command("uninstall")
    @click.option(
        "--shell",
        type=click.Choice(SUPPORTED_SHELLS),
        required=True,
        help="Shell to uninstall completion for.",
    )
    @click.option(
        "--path",
        "install_path",
        type=click.Path(path_type=Path),
        help="Override the completion script path.",
    )
    def completion_uninstall(shell, install_path):
        """Remove an installed shell completion script."""
        path = install_path or default_completion_path(shell)
        if not check_file(path, completion_source(shell)):
            click.echo(f"No {shell} completion installed at {path}")
            return

        path.unlink()
        click.echo(f"Removed {shell} completion from {path}")

    return completion
