#!/bin/sh
# Install from a checkout or from GitHub. This script runs in a subshell even if sourced.
todo_install_main() (
    set -eu
    unset CDPATH

    usage() {
        printf '%s\n' 'Usage: ./install.sh [install|update|status|uninstall]' \
          '  install     Install todo and todo-zen for this user (default)' \
          '  update      Reinstall from this checkout, or GitHub when run from stdin' \
          '  status      Show the managed executable and PATH status' \
          '  uninstall   Remove the managed commands and keep task data' \
          '  For a download of the Task Zen branch, set TODO_CHANNEL=task-zen.'
    }
    fail() { printf 'todo installer: %s\n' "$*" >&2; exit 1; }
    action=${1:-install}
    if [ "$#" -gt 1 ]; then usage >&2; exit 2; fi
    case "$action" in
        install|update|status|uninstall) ;;
        -h|--help|help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac

    work=$(mktemp -d "${TMPDIR:-/tmp}/todo-cli.XXXXXXXX") || fail "Could not create a temporary folder."
    work=$(cd -P "$work" && pwd -P)
    trap 'rm -rf "$work"' 0
    trap 'exit 1' HUP INT TERM

    download() {
        command -v curl >/dev/null 2>&1 || fail "Install curl or use a checkout with uv installed."
        url=$1 target=$2
        for attempt in 1 2 3; do
            # Reconnect quickly on a stalled route. Allow a steady slow link on the final try.
            if [ "$attempt" -lt 3 ]; then
                set -- --speed-time 20 --speed-limit 65536 --max-time 240
            else
                set -- --max-time 900
            fi
            if curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 15 \
                    "$@" -o "$target" "$url"; then
                return 0
            else
                code=$?
            fi
            [ "$attempt" -lt 3 ] || break
            case "$code" in
                5|6|7|16|18|22|28|35|52|55|56|92)
                    printf '%s\n' 'Download interrupted. Retrying on a new connection...' >&2 ;;
                *) break ;;
            esac
        done
        fail "Download failed. Check your connection and retry."
    }

    temporary_uv() {
        # SHA-256 of the official release archives. Nothing is extracted before verification.
        version=0.13.15
        case "$(uname -s)-$(uname -m)" in
            Darwin-arm64|Darwin-aarch64)
                platform=aarch64-apple-darwin
                expected=fd5de59c5e2bb987ee79ecfc4176973a0ad0befa8a8833e2dbf09a17678a6c21 ;;
            Darwin-x86_64)
                platform=x86_64-apple-darwin
                expected=75e3ab5a3697d6dcc63c1a164d22e1737b7f3d14f81ee0a139eae6727f95def5 ;;
            Linux-aarch64|Linux-arm64)
                platform=aarch64-unknown-linux-musl
                expected=eab6756903bfbaf27015064efa62cf673666824af90cae099f5ba309005fd133 ;;
            Linux-x86_64)
                platform=x86_64-unknown-linux-musl
                expected=9312d81a64fc84137f4dadcd7159dbe5d646abb5d1d409a7f3c5a3ba2f6eed3b ;;
            *) fail "Install uv for this platform first. See https://docs.astral.sh/uv/getting-started/installation/" ;;
        esac
        printf 'Using a temporary copy of uv %s.\n' "$version"
        download "https://github.com/astral-sh/uv/releases/download/$version/uv-$platform.tar.gz" "$work/uv.tgz"
        if command -v sha256sum >/dev/null 2>&1; then
            digest=$(sha256sum < "$work/uv.tgz")
        elif command -v shasum >/dev/null 2>&1; then
            digest=$(shasum -a 256 < "$work/uv.tgz")
        else
            fail "A SHA-256 checksum tool is required. Install shasum, sha256sum or uv first."
        fi
        [ "${digest%% *}" = "$expected" ] || fail "uv checksum mismatch. Nothing was installed."
        tar -xzf "$work/uv.tgz" -C "$work" "uv-$platform/uv" || fail "Could not extract uv."
        uv="$work/uv-$platform/uv"
    }
    if command -v uv >/dev/null 2>&1; then
        uv=$(command -v uv)
    elif [ -x "$HOME/.local/bin/uv" ]; then
        uv="$HOME/.local/bin/uv"
    else
        temporary_uv
    fi

    bin=$("$uv" tool dir --bin)
    tools=$("$uv" tool dir)
    exe="$bin/todo"
    managed="$tools/todo-cli/bin/todo"
    if [ -e "$exe" ] || [ -L "$exe" ]; then
        if [ ! "$exe" -ef "$managed" ] && [ "$(readlink "$exe" 2>/dev/null || :)" != "$managed" ]; then
            fail "Another program owns $exe. Move it aside or choose a different UV_TOOL_BIN_DIR."
        fi
    fi

    adopt_checkout_launcher=0
    zen_exe="$bin/todo-zen"
    zen_managed="$tools/todo-cli/bin/todo-zen"
    if [ "$action" = install ] || [ "$action" = update ] || { [ "$action" = uninstall ] && [ -e "$zen_managed" ]; }; then
        if [ -e "$zen_exe" ] || [ -L "$zen_exe" ]; then
            if [ ! "$zen_exe" -ef "$zen_managed" ] && [ "$(readlink "$zen_exe" 2>/dev/null || :)" != "$zen_managed" ]; then
                # The original iPhone beta linked this checkout's launcher by hand.
                # Let uv take ownership only of that exact symlink on update.
                if [ "$action" = update ] && [ -L "$zen_exe" ] && [ -f "$0" ] &&
                    [ "$zen_exe" -ef "$(dirname "$0")/ios/TaskZenTools/todo-zen" ]; then
                    adopt_checkout_launcher=1
                else
                    fail "Another program owns $zen_exe. Move it aside or choose a different UV_TOOL_BIN_DIR."
                fi
            fi
        fi
    fi

    show_status() {
        if [ ! -x "$exe" ]; then
            printf 'No managed todo command at %s.\n' "$exe"
            return
        fi
        "$exe" --version
        if [ -x "$zen_exe" ] && [ "$zen_exe" -ef "$zen_managed" ]; then "$zen_exe" --version; fi
        printf 'Executable: %s\n' "$exe"
        if [ "$(command -v todo || :)" != "$exe" ]; then
            quoted=$(printf '%s' "$bin" | sed "s/'/'\\\\''/g")
            printf 'Run this in your current shell, then add it to your shell profile for future sessions.\n'
            printf "  export PATH='%s':\"\$PATH\"\n" "$quoted"
        fi
    }

    case "$action" in
        status) show_status; exit 0 ;;
        uninstall)
            if [ -d "$tools/todo-cli" ]; then
                "$uv" tool uninstall todo-cli
            else
                printf '%s\n' 'Todo CLI is already uninstalled.'
            fi
            printf '%s\n' 'Task files, backups and settings were left in place.'
            exit 0 ;;
    esac

    # A script read by sh -s must not build a project in the caller's directory.
    source_dir=
    case "$0" in
        sh|*/sh|bash|*/bash|dash|*/dash|zsh|*/zsh) ;;
        *)
            if [ -f "$0" ]; then
                source_dir=$(cd -P "$(dirname "$0")" && pwd -P)
                if [ ! -e "$source_dir/pyproject.toml" ] && [ ! -e "$source_dir/src/todo_cli" ]; then
                    source_dir=
                fi
            fi ;;
    esac
    if [ -z "$source_dir" ]; then
        printf '%s\n' 'Downloading Todo CLI from GitHub...'
        case "${TODO_CHANNEL:-stable}" in
            stable)
                download 'https://codeload.github.com/Schaafd/todo_cli/tar.gz/refs/heads/master' "$work/todo.tgz"
                source_dir="$work/todo_cli-master" ;;
            task-zen)
                download 'https://codeload.github.com/Schaafd/todo_cli/tar.gz/refs/heads/codex/task-zen' "$work/todo.tgz"
                source_dir="$work/todo_cli-codex-task-zen" ;;
            *) fail "Use TODO_CHANNEL=stable or TODO_CHANNEL=task-zen." ;;
        esac
        tar -xzf "$work/todo.tgz" -C "$work" || fail "Could not extract the Todo CLI archive."
    fi
    cd -P "$source_dir" || fail "Cannot open the Todo CLI source directory."
    [ -f pyproject.toml ] && [ -f uv.lock ] && [ -f src/todo_cli/__init__.py ] ||
        fail "Incomplete Todo CLI checkout. Get a fresh copy with pyproject.toml, uv.lock and src/todo_cli."
    "$uv" export --frozen --no-dev --no-emit-project --no-hashes --no-header --no-annotate > "$work/constraints.txt"
    printf '%s\n' 'Installing Todo CLI and its dependencies...'
    set --
    if [ "$adopt_checkout_launcher" = 1 ]; then
        [ -L "$zen_exe" ] && [ "$zen_exe" -ef "$source_dir/ios/TaskZenTools/todo-zen" ] ||
            fail "The existing checkout launcher changed. Retry the update."
        set -- --force
    fi
    "$uv" tool install "$@" --quiet --python "${TODO_PYTHON:-3.12}" --constraints - \
        --reinstall-package todo-cli . < "$work/constraints.txt"
    [ -x "$exe" ] || fail "uv finished but the todo command is missing at $exe."
    show_status
    printf '%s\n' 'Run todo for your day or todo tui for the keyboard dashboard. Press ? for help. Check todo-zen --help for iCloud.'
)

todo_install_main "$@"
