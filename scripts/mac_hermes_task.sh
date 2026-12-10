#!/bin/sh
# $1 = provider, $2 = model id, $3 = runs, $4 = tag
P="$1"; M="$2"; N="${3:-3}"; TAG="$4"
H=/Users/rosalandgroves/.local/bin/hermes
export HERMES_HOME=/Users/rosalandgroves/.hermes/profiles/macqualification
cd /tmp/magqual-repo || exit 1
: > /tmp/magqual-runs-$TAG.txt
i=1
while [ "$i" -le "$N" ]; do
  git checkout -q -- . 2>/dev/null
  rm -f /tmp/usage-$TAG-$i.json
  S=$(date +%s)
  "$H" -z "The unit tests in this repository fail. Run python3 -m unittest -q, find the bug in stats.py, fix it, re-run the tests until they pass, then print DONE and the final test output." --provider "$P" --model "$M" --reasoning none --usage-file /tmp/usage-$TAG-$i.json > /tmp/run-$TAG-$i.log 2>&1
  E=$(date +%s)
  python3 -m unittest -q > /tmp/test-$TAG-$i.log 2>&1
  RC=$?
  echo "$TAG run=$i wall=$((E-S))s test_rc=$RC" | tee -a /tmp/magqual-runs-$TAG.txt
  i=$((i+1))
done
