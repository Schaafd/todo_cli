#!/usr/bin/env bash
# Source this file from a running Bash or Zsh shell. No startup file is edited.
if ! command -v todo >/dev/null 2>&1; then
    printf '%s\n' 'Install todo and put it on PATH before enabling completion.' >&2
    return 1 2>/dev/null || exit 1
fi

if [ -n "${ZSH_VERSION:-}" ]; then
    if ! command -v compdef >/dev/null 2>&1; then
        autoload -Uz compinit && compinit -D || return 1
    fi
    todo completion install --shell zsh && source "$HOME/.todo/completions/zsh/_todo"
elif [ -n "${BASH_VERSION:-}" ]; then
    todo completion install --shell bash && source "$HOME/.todo/completions/todo.bash"
else
    printf '%s\n' 'Use source ./completion_setup.sh in Bash or Zsh. For Fish use todo completion install --shell fish.' >&2
    return 1 2>/dev/null || exit 1
fi
