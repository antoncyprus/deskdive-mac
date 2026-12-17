#!/bin/sh
# Usage: sh build_voice.sh /path/to/DeskDive /new/build/folder
set -eu
base=$(cd "$(dirname "$0")" && pwd)
upstream=$1
dest=$2
mkdir -m 700 "$dest"
revision=2512eef6fbc2303199fb542af449004656607241
if ! git -C "$upstream" cat-file -e "$revision^{commit}" 2>/dev/null; then
    # Public source snapshot of DeskDive v0.3.0.
    revision=8ae75732f8a8aabd1a4f688baa1b2c56a4ec0783
fi
git -C "$upstream" archive "$revision" > "$dest/source.tar"
cd "$dest"
tar -xf source.tar
git apply --unidiff-zero "$base/deskdive-voice.patch"
cargo test --locked --release --target aarch64-apple-darwin --lib
cargo build --locked --release --target aarch64-apple-darwin
