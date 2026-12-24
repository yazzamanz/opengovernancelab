#!/usr/bin/env bash
# The two packs of Lovdata's open data (NLOD 2.0) that the tests are pinned to (issue #610). Used by .github/workflows/tests.yml.
#
#   bash scripts/test_packs.sh fetch   a pack that is not there, or is another edition, is read from the release test-packs,
#                                      or else from Lovdata; stops when what came is not the pinned edition
#   bash scripts/test_packs.sh keep    puts a pack the release does not have there, under its checksum (needs GH_TOKEN)
#
# Reads NLOD_PACK, NLOD_PACK_SHA256, NLOD_FORSKRIFT_PACK and NLOD_FORSKRIFT_PACK_SHA256. GITHUB_REPOSITORY names the repository.
set -euo pipefail
TAG=test-packs
RELEASE="${OGL_TEST_PACKS_ADDRESS:-https://github.com/${GITHUB_REPOSITORY:-yazzamanz/opengovernancelab}/releases/download/$TAG}"
LOVDATA="${OGL_LOVDATA_ADDRESS:-https://api.lovdata.no/v1/publicData/get}"

is_pinned() { [ -s "$1" ] && [ "$(sha256sum "$1" | cut -d ' ' -f 1)" = "$2" ]; }
kept_name() { echo "$(basename "$1" .tar.bz2)-${2:0:16}.tar.bz2"; }

fetch() {  # fetch FILE CHECKSUM
  local file="$1" sum="$2" from
  mkdir -p "$(dirname "$file")"
  for from in "" "$RELEASE/$(kept_name "$file" "$sum")" "$LOVDATA/$(basename "$file")"; do
    [ -z "$from" ] || curl -fsSL --retry 3 -o "$file" "$from" || continue
    if is_pinned "$file" "$sum"; then echo "$(basename "$file"): the pinned edition, from ${from:-the cache}"; return 0; fi
  done
  rm -f "$file"
  echo "::error::$(basename "$file") with checksum $sum is not in the cache, on the release $TAG or at Lovdata. Review Lovdata's newest pack and update the checksum in .github/workflows/tests.yml."
  return 1
}

keep() {  # keep FILE CHECKSUM
  local name
  name=$(kept_name "$1" "$2")
  is_pinned "$1" "$2"
  if gh release view "$TAG" --json assets --jq '.assets[].name' | grep -qx "$name"; then echo "$name is kept already"; return 0; fi
  cp "$1" "$(dirname "$1")/$name"
  gh release upload "$TAG" "$(dirname "$1")/$name"
}

case "${1:-}" in
  fetch) ;;
  keep)
    gh release view "$TAG" > /dev/null 2>&1 || gh release create "$TAG" --latest=false --title "Law packs the tests are pinned to (data)" \
      --notes "Data, not a version of the code. Editions of Lovdata's open packs of current law (NLOD 2.0, kilde: Lovdata) that the tests read. Lovdata serves only the newest edition. See scripts/test_packs.sh." ;;
  *) echo "use: test_packs.sh fetch|keep" >&2; exit 2 ;;
esac
"$1" "$NLOD_PACK" "$NLOD_PACK_SHA256"
"$1" "$NLOD_FORSKRIFT_PACK" "$NLOD_FORSKRIFT_PACK_SHA256"
