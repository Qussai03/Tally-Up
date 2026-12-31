#!/bin/bash
# This file lives in Tally Up.app/Contents/Resources, inside the project folder.
cd "$(dirname "$0")/../../.." || exit 1

fail() {
    echo
    echo "$1"
    echo
    read -r -p "Press Enter to close this window. " _
    exit 1
}

# Skips macOS's placeholder python3 and git, which only pop up an installer.
usable() {
    local path
    path=$(command -v "$1") || return 1
    case "$path" in
        /usr/bin/*) xcode-select -p >/dev/null 2>&1 || return 1 ;;
    esac
    return 0
}

if [ -d .git ] && usable git && [ "$(git rev-parse --abbrev-ref HEAD 2>/dev/null)" = main ]; then
    echo "Checking for updates..."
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

# Reinstall whenever an update changes requirements.txt.
if ! cmp -s requirements.txt .venv/.installed-requirements; then
    echo "Installing what the app needs..."
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt ||
        fail "Couldn't install what the app needs. Check your internet connection and try again."
    cp requirements.txt .venv/.installed-requirements
fi

echo "Starting Tally Up. It opens in your browser in a moment."
echo "Keep this window open while you use the app; close it to stop the app."
echo
exec .venv/bin/streamlit run src/app.py \
    --server.address localhost \
    --browser.gatherUsageStats false
