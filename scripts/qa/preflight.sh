#!/bin/bash
# preflight.sh : before a QA run: pack drift against CI pins, main's CI state, live site up.
. "$(dirname "$0")/env.sh"
for p in gjeldende-lover:NLOD_PACK_SHA256 gjeldende-sentrale-forskrifter:NLOD_FORSKRIFT_PACK_SHA256; do
  f=${p%%:*}; var=${p##*:}; pin=$(grep -oP "^\s+$var: \K[0-9a-f]+" $REPO/.github/workflows/tests.yml)
  have=$(sha256sum $QPACKS/$f.tar.bz2 | cut -c1-64)
  [ "$pin" = "$have" ] && echo "pack $f: matches pin" || echo "pack $f: DRIFT (pin ${pin:0:12}, local ${have:0:12})"
done
gh api repos/yazzamanz/opengovernancelab/commits/main/check-runs --jq '.check_runs[] | "main check \(.name): \(.conclusion // .status)"'
curl -s -o /dev/null -w "live site: %{http_code}\n" -m 20 https://forvaltningstvilling.netlify.app/
