#!/usr/bin/env bash
# Two source trees and no jars: develop and the candidate head of feat/mate-distance-bounds.
set -euo pipefail
git worktree add -q --detach ../src-dev 22735a51
git worktree add -q --detach ../src-cand 78b80ff7
