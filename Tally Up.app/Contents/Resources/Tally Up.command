#!/bin/bash
# Tally Up's launcher. Tally Up.app opens this in Terminal when it's double-clicked.
#
# Each time, it offers any update published on GitHub, installs what the app
# needs (only the first time, or when an update needs something new), and opens
# the app in your browser. Your statements, tags and settings are never part of
# an update, so updating can't touch them. Close this window to stop the app.

# This file sits in Tally Up.app/Contents/Resources; the project folder holds the app.
cd "$(dirname "$0")/../../.." || exit 1

fail() {
    echo
    echo "$1"
    echo
    read -r -p "Press Enter to close this window. " _
    exit 1
}

# macOS ships placeholder python3 and git commands that only pop up an installer
# until Apple's command line tools are installed. Skip those rather than trigger it.
usable() {
    local path
    path=$(command -v "$1") || return 1
    case "$path" in
        /usr/bin/*) xcode-select -p >/dev/null 2>&1 || return 1 ;;
    esac
    return 0
}

# --- Updates --------------------------------------------------------------
# Only for a copy installed with git clone that is on main. A downloaded zip, or
# a developer's other branch, is left alone.
if [ -d .git ] && usable git && [ "$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" = main ]; then
    echo "Checking for updates..."
    # Give up on a stalled connection after about 10 seconds, and never ask for a password.
    if GIT_TERMINAL_PROMPT=0 GIT_HTTP_LOW_SPEED_LIMIT=1000 GIT_HTTP_LOW_SPEED_TIME=10 \
        git fetch --quiet origin main 2>/dev/null; then
        behind=$(git rev-list --count HEAD..origin/main 2>/dev/null || echo 0)
        if [ "$behind" -gt 0 ]; then
            echo
            echo "An update is available. What's new:"
            git log --format='  - %s' HEAD..origin/main | head -n 15
            echo
            read -r -p "Install it now? [Y/n] " answer
            case "$answer" in
                [nN]*) echo "Skipped. You'll be asked again next time." ;;
                *)
                    if git merge --quiet --ff-only origin/main >/dev/null 2>&1; then
                        echo "Updated."
                    else
                        echo "The update couldn't be installed, probably because files in"
                        echo "this folder were edited by hand. Starting the version you have."
                    fi
                    ;;
            esac
        else
            echo "You have the latest version."
        fi
    else
        echo "Couldn't reach GitHub to check for updates. Starting the version you have."
    fi
    echo
fi

# --- Setup ----------------------------------------------------------------
if ! .venv/bin/python -c "" >/dev/null 2>&1; then
    python=""
    for candidate in python3.14 python3.13 python3.12 python3.11 python3; do
        if usable "$candidate" &&
            "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
            python=$candidate
            break
        fi
    done
    [ -n "$python" ] || fail "Tally Up needs Python 3.11 or newer. Install it from
https://www.python.org/downloads/ and then open Tally Up again."

    echo "First-time setup. This takes a minute or two and only happens once."
    "$python" -m venv --clear .venv || fail "Couldn't create the app's Python environment."
fi

# Install the libraries again whenever requirements.txt has changed (an update
# may need a new one). The copy in .venv records what was last installed.
if ! cmp -s requirements.txt .venv/.installed-requirements; then
    echo "Installing what the app needs..."
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt ||
        fail "Couldn't install what the app needs. Check your internet connection and try again."
    cp requirements.txt .venv/.installed-requirements
fi

# --- Start ----------------------------------------------------------------
echo "Starting Tally Up. It opens in your browser in a moment."
echo "Keep this window open while you use the app; close it to stop the app."
echo
# localhost: other devices on the network can't open it. No usage statistics sent.
exec .venv/bin/streamlit run src/app.py \
    --server.address localhost \
    --browser.gatherUsageStats false
