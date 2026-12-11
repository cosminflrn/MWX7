#!/bin/sh
# Version: package.json's, then the commit time (UTC). The history is one amended commit, so the time keeps every
# build newer than the last.
cd "$(dirname "$0")/.." || exit 1
v=$(sed -n 's/^ *"version": *"\([0-9.]*\)".*/\1/p' package.json | head -n 1)
echo "$v.$(TZ=UTC git log -1 --format=%cd --date=format-local:%Y%m%d%H%M)"
