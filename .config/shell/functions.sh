#!/usr/bin/env zsh
# shellcheck shell=bash # ShellCheck has no zsh mode, so lint as bash.
###############################################################################
# Shell Functions
#
# DESCRIPTION
#   My personal shell functions.
#
#   A shell function is a reusable block of code that you can define once and
#   then call multiple times by name. Functions are more powerful than aliases
#   because they can accept parameters, contain complex logic, and span
#   multiple lines.
#
#   This file is sourced by .zshrc.
#
# INSTALLATION
#   Symlink file to $XDG_CONFIG_HOME/shell/functions.sh:
#
#     ln -s .config/shell/functions.sh $XDG_CONFIG_HOME/shell/functions.sh
###############################################################################

fh_init() {
  # Auth gcloud (Function Dev) + read-only `gws`.
  gcp_auth function-dev --gws
  # Auth gcloud (Function Prod).
  gcp_auth function-prod
}

# See: https://junegunn.github.io/fzf/tips/ripgrep-integration/
rfv() (
  RELOAD='reload:rg --column --color=always --smart-case {q} || :'
  # shellcheck disable=SC2016 # Expanded by the shell fzf spawns, not here.
  OPENER='if [[ $FZF_SELECT_COUNT -eq 0 ]]; then
            vim {1} +{2}     # No selection. Open the current line in Vim.
          else
            vim +cw -q {+f}  # Build quickfix list for the selected items.
          fi'
  fzf --disabled --ansi --multi --tmux \
    --bind "start:$RELOAD" --bind "change:$RELOAD" \
    --bind "enter:become:$OPENER" \
    --bind "ctrl-o:execute:$OPENER" \
    --bind 'alt-a:select-all,alt-d:deselect-all,ctrl-/:toggle-preview' \
    --delimiter : \
    --preview 'bat --style=full --color=always --highlight-line {2} {1}' \
    --preview-window '~4,+{2}+4/3,<80(up)' \
    --query "$*"
)

gcp_current_config() (
  gcloud config configurations list --filter="is_active:true" --format="value(name)" 2>/dev/null
)

# Automatically activate the Poetry environment when entering a directory that
# belongs to a Poetry project (the current directory or any ancestor contains a
# pyproject.toml with a Poetry section). Deactivates and restores the default
# pyenv virtualenv when leaving the project tree.
#
# The Python version is resolved from the `python` dependency in pyproject.toml
# (e.g., "^3.12", "~=3.12", ">=3.12") and matched to the latest installed
# pyenv version for that minor release.
#
# The activated project root is tracked in _POETRY_ACTIVE_ROOT so that moving
# between subdirectories of the same project (or re-entering it) is a no-op,
# avoiding a redundant ~0.3s `poetry env activate` on every chpwd.
_poetry_auto_activate() {
  # Walk up to the nearest ancestor containing a pyproject.toml.
  local root=$PWD
  while [[ $root != / && ! -f $root/pyproject.toml ]]; do
    root=${root:h}
  done

  if [[ -f $root/pyproject.toml ]] && grep -q '\[tool\.poetry\]' "$root/pyproject.toml" 2>/dev/null; then
    # Already active for this project: nothing to do.
    [[ $root == "$_POETRY_ACTIVE_ROOT" ]] && return

    # Extract the minor version (e.g., "3.12") from the Python dependency.
    local py_constraint
    py_constraint=$(grep -E '^\s*python\s*=' "$root/pyproject.toml" | head -1 | grep -oE '[0-9]+\.[0-9]+')
    if [[ -z "$py_constraint" ]]; then
      return
    fi

    # Find the latest installed pyenv version matching that minor release.
    local py_version
    py_version=$(pyenv versions --bare 2>/dev/null |
      grep -E "^${py_constraint}\.[0-9]+$" |
      sort -t. -k3 -n |
      tail -1)
    if [[ -z "$py_version" ]]; then
      echo "pyenv: no installed version matches ${py_constraint}.x"
      return
    fi

    # Deactivate any active virtualenv before activating the new one.
    deactivate 2>/dev/null
    pyenv deactivate 2>/dev/null
    pyenv shell --unset 2>/dev/null
    pyenv shell "$py_version"
    eval "$(poetry env activate 2>/dev/null)"
    export _POETRY_ACTIVE_ROOT=$root
  elif [[ -n "$_POETRY_ACTIVE_ROOT" ]]; then
    # Left the Poetry project tree. Restore defaults.
    unset _POETRY_ACTIVE_ROOT
    deactivate 2>/dev/null
    pyenv shell --unset
    pyenv activate default 2>/dev/null
  fi
}

autoload -U add-zsh-hook
add-zsh-hook chpwd _poetry_auto_activate

# Activate a gcloud configuration and authenticate. Runs `gcloud auth login`
# and `gcloud auth application-default login` after switching configurations.
#
# NOTE: Adding gmail scopes (gmail.readonly, gmail.modify) causes "This app
# is blocked" from Google. Use the Gmail MCP connector via Claude.ai instead.
#
# Options:
#   --gws  Include Google Workspace scopes (cloud-platform, drive.readonly)
#          and save a per-profile ADC file for the gws wrapper.
#
# Usage:
#   gcp_auth                 # Authenticate with the current configuration.
#   gcp_auth personal        # Switch to "personal" and authenticate.
#   gcp_auth function-dev    # Switch to "function-dev" and authenticate.
#   gcp_auth --gws           # Authenticate with Google Workspace scopes.
#   gcp_auth personal --gws  # Switch to "personal" and authenticate with
#                            # Google Workspace scopes.
gcp_auth() {
  local config="" gws=0
  for arg in "$@"; do
    case "$arg" in
      --gws) gws=1 ;;
      *) config="$arg" ;;
    esac
  done

  if [[ -n "$config" ]]; then
    gcloud config configurations activate "$config" || return 1
  fi

  gcloud auth login || return 1

  if ((gws)); then
    gcloud auth application-default login \
      --scopes="https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/drive.readonly" ||
      return 1
    local active
    active=$(gcp_current_config)
    cp ~/.config/gcloud/application_default_credentials.json \
      ~/.config/gcloud/adc-"${active}".json
    echo "Saved ADC for ${active}."
  else
    gcloud auth application-default login || return 1
  fi
}

# Switch gws between Personal (native OAuth) and Function Health (gcloud ADC).
#
# Usage:
#   gws_use personal  # Use native gws auth (full drive scope).
#   gws_use function  # Use gcloud ADC (drive.readonly).
gws_use() {
  case "$1" in
    personal | function) export GWS_PROFILE="$1" ;;
    *) echo "Usage: gws_use personal|function" && return 1 ;;
  esac
  echo "gws profile: $GWS_PROFILE"
}

# Wrap gws (Google Workspace CLI) to automatically inject a Google access token
# via per-profile ADC credentials when using the Function Health profile. This
# bypasses `gws auth setup`, which requires creating an OAuth client in the GCP
# project.
#
# When GWS_PROFILE is "personal", gws uses its native auth (via `gws auth
# login`). When "function", it injects a token from the saved Function Health
# ADC file. Auth each profile once with `gcp_auth <config> --gws` to save the
# ADC credentials.
gws() (
  if [[ "${GWS_PROFILE:-}" == "personal" ]]; then
    unset GOOGLE_WORKSPACE_CLI_TOKEN GOOGLE_WORKSPACE_PROJECT_ID
    unset GOOGLE_WORKSPACE_CLI_CREDENTIALS_FILE GOOGLE_WORKSPACE_CLI_CONFIG_DIR
    unset GOOGLE_APPLICATION_CREDENTIALS
    command gws "$@"
    return
  fi
  local adc=~/.config/gcloud/adc-function-dev.json
  if [[ ! -f "$adc" ]]; then
    echo "No saved ADC for function-dev. Run: gcp_auth function-dev --gws" >&2
    return 1
  fi
  local project token
  # The safe-chain python3 shim can write warnings to stdout.
  project=$(jq -r '.quota_project_id // ""' "$adc") || return 1
  if ! token=$(GOOGLE_APPLICATION_CREDENTIALS="$adc" gcloud auth application-default print-access-token) ||
    [[ -z "$token" || "$token" == *[[:space:]]* ]]; then
    echo "gws: failed to obtain a Function Health access token" >&2
    return 1
  fi
  GOOGLE_WORKSPACE_CLI_TOKEN="$token" GOOGLE_WORKSPACE_PROJECT_ID="$project" command gws "$@"
)

# Launch Claude Code on the Function Health Enterprise account. The account
# lives in its own config directory (`~/.claude-fh`) so its login, sessions,
# projects and connectors never mix with the personal account in `~/.claude`.
# The harness (hooks, rules, skills, settings.json) is the same set of
# dotfiles symlinks in both; see the Claude Code section of `install`.
claude-fh() {
  CLAUDE_CONFIG_DIR="${HOME}/.claude-fh" command claude --dangerously-skip-permissions "$@"
}

# Launch Codex with the Function Health login and session history.
codex-fh() {
  CODEX_HOME="${HOME}/.codex-fh" command codex "$@"
}

# Show which account each Claude Code config directory is logged into.
claude-accounts() {
  local dir cfg
  for dir in "${HOME}/.claude" "${HOME}/.claude-fh"; do
    cfg="${dir}/.claude.json"
    [[ "$dir" == "${HOME}/.claude" ]] && cfg="${HOME}/.claude.json"
    if [[ -f "$cfg" ]]; then
      printf '%s: ' "$dir"
      python3 -c "import json,sys; a=json.load(open(sys.argv[1])).get('oauthAccount') or {}; print(a.get('emailAddress','(not logged in)'), '|', a.get('organizationName',''))" "$cfg"
    else
      printf '%s: (not logged in)\n' "$dir"
    fi
  done
}
