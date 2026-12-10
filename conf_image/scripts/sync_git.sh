#!/bin/sh
set -e

# --- CONFIGURATION ---
REPO_URL="https://github.com/Wissalguarni/gei-mobile-robotic-nxpcup.git"
DEST_DIR="/git_nxp_cup"
# ---------------------

if [ -z "$1" ]; then
    echo "Usage : $0 <nom_de_la_branche>"
    exit 1
fi

BRANCH="$1"

if [ ! -d "$DEST_DIR/.git" ]; then
    echo "Premier clonage de la branche '$BRANCH'..."
    git clone --depth 1 -b "$BRANCH" --single-branch "$REPO_URL" "$DEST_DIR"
else
    echo "Mise a jour de la branche '$BRANCH'..."
    cd "$DEST_DIR"
    git remote set-url origin "$REPO_URL"
    git fetch --depth 1 origin "$BRANCH"
    git checkout -B "$BRANCH" FETCH_HEAD
    git reset --hard FETCH_HEAD
fi

cd "$DEST_DIR"

git submodule sync --recursive
git submodule init
git submodule foreach --recursive 'git config remote.origin.fetch "+refs/heads/*:refs/remotes/origin/*"'
git submodule update --remote --init --recursive --depth 1 || {
    git submodule foreach --recursive 'git config remote.origin.fetch "+refs/heads/*:refs/remotes/origin/*"'
    git submodule update --remote --init --recursive --depth 1
}
git submodule foreach --recursive 'git reset --hard HEAD'

echo "OK - Commit actif : $(git log -1 --oneline)"
