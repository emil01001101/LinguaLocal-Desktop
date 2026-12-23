#!/bin/sh
# Cross-compile LinguaLocal.exe on Linux (apt install gcc-mingw-w64-x86-64).
# Usage: launcher/build.sh <version> <output.exe>     e.g. launcher/build.sh 5.2.0 dist/LinguaLocal.exe
set -eu
here=$(cd "$(dirname "$0")" && pwd)
version=$1; out=$2
comma=$(echo "$version" | tr . ,),0
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
x86_64-w64-mingw32-windres -I"$here" -DVERSION_COMMA="$comma" -DVERSION_TEXT="\\\"$version\\\"" \
    "$here/launcher.rc" -O coff -o "$tmp/res.o"
x86_64-w64-mingw32-gcc -O2 -s -municode -mwindows -static -Wall -Wextra \
    "$here/launcher.c" "$tmp/res.o" -o "$out"
echo "$out"
