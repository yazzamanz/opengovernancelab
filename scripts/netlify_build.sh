#!/usr/bin/env bash
# Builds the portal as plain files in dist/, for Netlify or any host that runs a build and serves a folder.
#
#   bash scripts/netlify_build.sh
#
# What it does, in order: installs this repository, fetches Lovdata's two packs of current law (NLOD 2.0), builds the
# law graph, reads Brønnøysund's register of reporting forms, Lovdata's packs of Norsk Lovtidend (where each act came from, the sections it marks as changed, and the local regulations of avd. II), Stortinget's hearings and law cases, the ministries' newest consultations, SSB's figures for service areas, the services in Felles datakatalog and Regel-IDE's open service catalogue at a pinned commit, makes the build (hard checks; a failed check stops here and nothing is published), loads it, and writes
# it out as plain files with the portal page (docs/adr/0003). Netlify then publishes dist/.
#
# Set OGL_PACKS_DIR to a folder that already holds the two packs to build without fetching them.
#
# The work has two parts (docs/adr/0004, issue #903): the data, from the sources to the database file, and the pages made from it. The workflow
# portal-data makes the data on GitHub. On Netlify this script takes it from there when it was made by the same code, and makes only the pages;
# when there is none, it makes both. OGL_TAKE_DATA=0 always makes both, and =1 takes the data elsewhere than on Netlify too.
# OGL_KEEP_DATA=FOLDER makes the data, keeps it in FOLDER and stops there: that is what the workflow runs.
#
# Steps that only compute are run through scripts/step_store.py: what one made is kept, and taken again by the next build
# when nothing it read has changed (issue #432). On Netlify the store is in the build cache, which production and each
# deploy preview keep apart. Elsewhere there is none unless OGL_STORE_DIR names a folder. OGL_STORE_DIR= (empty) builds
# everything anew. The checks and the build itself always run.
set -euo pipefail

cd "$(dirname "$0")/.."
WORK="${OGL_WORK_DIR:-.netlify-work}"
PACKS="${OGL_PACKS_DIR:-$WORK/packs}"
PYTHON="${PYTHON:-python}"
mkdir -p "$WORK" "$PACKS"
if [ -n "${OGL_STORE_DIR+set}" ]; then
  STORE="$OGL_STORE_DIR"
elif [ "${NETLIFY:-}" = "true" ]; then
  STORE="${NETLIFY_BUILD_BASE:-/opt/build}/cache/ogl-steps"  # Netlify keeps this folder from one build to the next
else
  STORE=""
fi
# What the readers found in each file of Lovdata's packs is kept beside it, for the nights when a few of the files changed
# (law_graph_agent.kept). The build's own step reads the packs too, so it is said here for all of them.
unset OGL_KEPT_DIR
[ -z "$STORE" ] || export OGL_KEPT_DIR="$STORE/files"
# Whether a store from an earlier build was there when this one began (data/store.json says so at the end).
store_found=false
if [ -n "$STORE" ] && [ -d "$STORE" ]; then store_found=true; fi
# stored NAME --out PATH -- the step as it would stand after "python"
stored() { "$PYTHON" scripts/step_store.py --store "$STORE" --tally "$WORK/store-tally" ${OGL_KEPT_DIR:+--ignore "$OGL_KEPT_DIR"} --name "$@"; }
rm -f "$WORK/store-tally"

# When the build stops, the last lines of the log say in which step and with which exit code, and show the end of each
# log the step wrote, so that a failed night's build can be read without running it again (issue #189).
# The very last line has all of it at once: the step, the exit code, the memory, and the source when one could not be read.
memory() {  # what the container itself says of its memory (cgroup version 2, else version 1); nothing here can stop the script
  local at="${OGL_CGROUP_DIR:-/sys/fs/cgroup}" peak limit ended
  peak=$(cat "$at/memory.peak" 2> /dev/null || cat "$at/memory/memory.max_usage_in_bytes" 2> /dev/null || true)
  limit=$(cat "$at/memory.max" 2> /dev/null || cat "$at/memory/memory.limit_in_bytes" 2> /dev/null || true)
  ended=$(cat "$at/memory.events" "$at/memory/memory.oom_control" 2> /dev/null | sed -n 's/^oom_kill //p' | head -n 1 || true)
  case "$peak" in ''|*[!0-9]*) peak="not known" ;; *) peak="$((peak / 1048576)) MB" ;; esac
  case "$limit" in ''|*[!0-9]*|9223372036854??????) limit="no limit known" ;;  # the last is how version 1 says that there is none
    *) limit="limit $((limit / 1048576)) MB" ;; esac
  echo "most memory used $peak ($limit), processes ended for lack of memory: ${ended:-not known}"
}
rm -f "$WORK/failed-source"
# What the jobs of an earlier run in this work folder said is not about this one: a job whose files are there is not started.
rm -f "$WORK/stortinget.log" "$WORK/registers.log" "$WORK/ssb.log" "$WORK/helsedirektoratet.log"
from_source() {  # from_source NAME COMMAND...: when the command fails, NAME is the source to blame
  local name="$1" code=0
  shift
  "$@" || code=$?
  [ "$code" -eq 0 ] || printf '%s\t%s\n' "${JOB:-}" "$name" >> "$WORK/failed-source"
  return "$code"
}
source_failed() {  # stop when a source has failed in a job beside the rest, and show the job's own words
  local job
  [ -s "$WORK/failed-source" ] || return 0
  job=$(head -n 1 "$WORK/failed-source" | cut -f 1)
  tail -n 20 "$WORK/$job.log" >&2 || true
  exit 1
}
STEP="start"
step() {
  source_failed  # a source asked beside the rest: stop now, and not in the step that would have needed it
  STEP="$1"
  echo "== $1"
  touch "$WORK/.step-started"
}
stopped() {
  local code=$?
  trap '' TERM HUP  # a signal that comes now must not cut the last lines short (issue #1130)
  [ "$code" -eq 0 ] && return 0
  local job source="" words=""
  if [ -s "$WORK/failed-source" ]; then  # read before the jobs are ended below: they did not fail
    source=$(head -n 1 "$WORK/failed-source" | cut -f 2)
    job=$(head -n 1 "$WORK/failed-source" | cut -f 1)
    words=$(sed -n 's/^error: //p' "$WORK/$job.log" 2> /dev/null | tail -n 1 | cut -c 1-300 || true)  # the connector's own: which table, which status
  fi
  for job in $(jobs -p); do  # nobody needs what is still being fetched
    pkill -P "$job" 2> /dev/null || true
    kill "$job" 2> /dev/null || true
  done
  { wait || true; } 2> /dev/null  # so that the shell's own words about them do not come after the last line
  echo "build stopped in step \"$STEP\" with exit code $code" >&2
  for log in "$WORK"/*.log; do
    if [ -f "$log" ] && [ -f "$WORK/.step-started" ] && ! [ "$WORK/.step-started" -nt "$log" ]; then
      echo "-- the last lines of $log" >&2
      tail -n 30 "$log" >&2
    fi
  done
  # The shell can say that a killed command was "Hangup" or "Terminated" at any later point, also after the line below (issue #930):
  # from here on its own words go nowhere, and only the last line is written to the log.
  exec 3>&2 2> /dev/null
  echo "build stopped: step \"$STEP\", exit code $code, $(memory)${source:+; because of a source: $source could not be read, or its answer did not pass the checks${words:+ ($words)}}" >&3
  return "$code"
}
trap stopped EXIT
# Ended from outside: the last line is written then too. The signal goes to every process in the group, so a command can be ended by it and make the script
# begin to stop before the script's own signal comes (issue #1130). "exit" would then leave at once without a word, so the last lines are written from here.
ended() {
  trap '' TERM HUP
  trap - EXIT
  (exit "$1") || stopped || true
  exit "$1"
}
trap 'ended 143' TERM
trap 'ended 129' HUP

step "install"
# The conformance extra (rdflib, pyshacl) reads Regel-IDE's JSON-LD catalogue and checks it against CPSV-AP-NO (issue #209).
"$PYTHON" -m pip install --quiet --disable-pip-version-check -e ".[conformance]"

# Data made by the same code is taken when it is at most a day and a half old and, for the live site, Lovdata has published nothing newer. The nightly
# build is there to get new data, so it takes only what is a few hours old.
step "the data, when it is made already"
DATA="$WORK/portal-data"
data_taken=false
data_made_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
if [ -n "${NETLIFY:-}" ]; then take_data="${OGL_TAKE_DATA:-1}"; else take_data="${OGL_TAKE_DATA:-0}"; fi
if [ "$take_data" = "1" ] && [ -z "${OGL_KEEP_DATA:-}" ]; then
  hours=36
  if [ -n "${INCOMING_HOOK_TITLE:-}${INCOMING_HOOK_URL:-}" ]; then hours=6; fi
  newest=()
  if [ "${CONTEXT:-production}" = "production" ]; then newest=(--no-newer-law); fi
  if "$PYTHON" scripts/portal_data.py take --out "$DATA" --hours "$hours" ${newest[@]+"${newest[@]}"} ${OGL_DATA_ADDRESS:+--address "$OGL_DATA_ADDRESS"}; then data_taken=true; fi
fi
if [ "$data_taken" = "true" ]; then
  build=$(cat "$DATA/build")
  data_made_at=$(cat "$DATA/made_at")
  PACKS="$DATA"  # the very packs the data was made from
  reused=0
  steps=0
  borders=()
  [ ! -s "$DATA/kommunegrenser.json" ] || borders=(--kommune-borders "$DATA/kommunegrenser.json")
  earlier_law=()
  [ ! -s "$DATA/earlier_law_versions.json" ] || earlier_law=(--earlier-law-versions "$DATA/earlier_law_versions.json")
  rm -rf "$WORK/served" dist
  mkdir -p "$WORK/served"
  mv "$DATA/portal.sqlite" "$WORK/served/$build.sqlite"
else  # THE DATA PART: from here to "end of the data part" the lines are not indented

# The sources that are asked over the network, apart from Lovdata's packs, are asked beside the rest: at the pace each one
# allows they take minutes of waiting, and the law graph can be made meanwhile (issue #432). Each publisher has one job
# that asks for one thing at a time, so no site is asked more often than before. Each job is waited for in the step that
# needs it. If a source cannot be read the script stops at the next step it comes to, and the live site stays as it is.
beside() {  # beside NAME COMMAND...: start it, with its words in $WORK/NAME.log
  local name="$1"
  shift
  { JOB="$name"; "$@"; } > "$WORK/$name.log" 2>&1 &
  printf -v "job_$name" %s "$!"
}
wait_for() {  # wait_for NAME WHAT: stop here when it failed; nothing to wait for when it was never started
  local job="job_$1"
  if [ -n "${!job:-}" ] && ! wait "${!job}"; then
    source_failed
    tail -n 20 "$WORK/$1.log" >&2
    echo "$2 could not be read" >&2
    exit 1
  fi
}

step "the sources that are asked (beside the rest)"
CASES="${OGL_STORTINGET_DIR:-$WORK/stortinget}"
FORMS="${OGL_FORMS_DIR:-$WORK/forms}"
KORDIR="${OGL_KOR_DIR:-$WORK/kor}"
FDKDIR="${OGL_FDK_DIR:-$WORK/fdk}"
SSBDIR="${OGL_SSB_DIR:-$WORK/ssb}"
HDDIR="${OGL_HELSEDIR_DIR:-$WORK/helsedirektoratet}"
HEARDIR="${OGL_HEARINGS_DIR:-$WORK/hearings}"
RIDIR="${OGL_REGELIDE_DIR:-$WORK/regelide}"
MINDIR="${OGL_MINISTRY_DIR:-$WORK/ministry}"
FORMDEFDIR="${OGL_FORM_DEFINITIONS_DIR:-$WORK/form-definitions}"
mkdir -p "$CASES" "$FORMS" "$KORDIR" "$FDKDIR" "$SSBDIR" "$HDDIR" "$HEARDIR" "$RIDIR" "$MINDIR" "$FORMDEFDIR"

# What the ministries' pages show (issue #634) comes from four files: the state budget from DFØ's open file, the newest budget as Stortinget
# adopted it, Riksrevisjonen's findings from Stortinget's open data, and SSB's figures on the state's services. Each is asked for in the
# job of its publisher, once a day in UTC: a build by day takes what an earlier build got the same day (scripts/same_day.py), and only the
# nightly build always asks. None of them stops the build. When one cannot be read, the page says in words that the part was not fetched.
# Set OGL_MINISTRY_DIR (and OGL_SSB_DIR for SSB's) to a folder that already holds the files to build without asking.
once_a_day() {  # once_a_day WHAT FILE FOLDER SESSION COMMAND...: SESSION is empty for what has none
  local what="$1" file="$2" folder="$3" session="$4"
  shift 4
  if [ -s "$folder/$file" ]; then return 0; fi
  if [ -n "$STORE" ] && [ -z "${INCOMING_HOOK_TITLE:-}${INCOMING_HOOK_URL:-}" ]; then
    if "$PYTHON" scripts/same_day.py take --what "$what" --store "$STORE/today" --out "$folder" ${session:+"$session"}; then return 0; fi
  fi
  if ! "$@"; then
    rm -f "$folder/$file"
    if [ -n "${ABSENT:-}" ]; then echo "$ABSENT"; else echo "[ministries] $what could not be read: the ministries' pages say that this part was not fetched"; fi
    return 0
  fi
  if [ -n "$STORE" ]; then "$PYTHON" scripts/same_day.py keep --what "$what" --store "$STORE/today" --out "$folder" ${session:+"$session"}; fi
}
ask_dfo() { once_a_day state-budget state_budget_lines.jsonl "$MINDIR" "" "$PYTHON" -m dfo_statsregnskap appropriations --out "$MINDIR"; }
beside dfo ask_dfo

# Stortinget's law cases for the two newest sessions, with the events of each case and its vote counts (NLOD, by the
# terms of Stortinget's data service). It is a few hundred requests and takes some minutes at the pace the service
# allows. A session starts on 1 October.
# A build by day takes the answers an earlier build got the same day in UTC, and never older ones (scripts/same_day.py, issue
# #432). The nightly build is started by a build hook and always asks for every case, and so does a build with no store.
# When a case still cannot be read after some minutes of trying, the build stops. Only a deploy preview or a build on someone's own machine goes
# on, with the newest answers it has kept, and says which day they are from; the script refuses it to every other build (issue #832).
# The lists of committee hearings for the same sessions, with cases and deadlines, are asked for first, one request each and in
# every build (issues #121 and #162). They are kept too, only for when Stortinget cannot be read: then the same rule holds as for the cases (issue #881).
# The files of the two sessions are written to a folder of their own, and moved into place only when both are read, so that a build that fails or
# is ended in between leaves no half set for the next build in the same work folder (issue #935).
# Set OGL_STORTINGET_DIR to a folder that already holds stortinget_law_cases_{session}.jsonl files, and OGL_HEARINGS_DIR to
# one that holds stortinget_hearing_list_{session}.jsonl and consultation_feed.jsonl, to build without asking.
ask_stortinget() {
  local sessions session asking="$CASES/.asking"
  sessions=$("$PYTHON" -c "import datetime; d = datetime.date.today(); y = d.year if d.month >= 10 else d.year - 1; print(f'{y - 1}-{y} {y}-{y + 1}')") || return 1
  if [ -n "$STORE" ] && [ -z "${INCOMING_HOOK_TITLE:-}${INCOMING_HOOK_URL:-}" ]; then
    # shellcheck disable=SC2086  # the sessions are two words
    if "$PYTHON" scripts/same_day.py take --store "$STORE/today" --out "$CASES" $sessions; then return 0; fi
  fi
  rm -rf "$asking"  # what a run that was ended left there
  mkdir -p "$asking"
  for session in $sessions; do
    if "$PYTHON" -m stortinget law-cases "$session" --out "$asking"; then continue; fi
    rm -rf "$asking"
    # shellcheck disable=SC2086
    if [ -n "$STORE" ] && "$PYTHON" scripts/same_day.py older --store "$STORE/today" --out "$CASES" $sessions; then return 0; fi
    from_source "Stortinget" false || return 1
  done
  mv "$asking"/* "$CASES"/ || return 1
  rmdir "$asking"
  # shellcheck disable=SC2086
  if [ -n "$STORE" ]; then "$PYTHON" scripts/same_day.py keep --store "$STORE/today" --out "$CASES" $sessions; fi
}
ask_hearing_lists() {
  local sessions session
  sessions=$("$PYTHON" -c "import datetime; d = datetime.date.today(); y = d.year if d.month >= 10 else d.year - 1; print(f'{y - 1}-{y} {y}-{y + 1}')") || return 1
  for session in $sessions; do
    if "$PYTHON" -m stortinget hearings "$session" --list-only --out "$HEARDIR"; then continue; fi
    rm -f "$HEARDIR"/stortinget_hearing_list_*  # there were none before: the list of one session alone must not be taken for both the next time
    # shellcheck disable=SC2086  # the sessions are two words
    if [ -n "$STORE" ] && "$PYTHON" scripts/same_day.py older --what hearing-lists --store "$STORE/today" --out "$HEARDIR" $sessions; then return 0; fi
    from_source "Stortinget" false || return 1
  done
  # shellcheck disable=SC2086
  if [ -n "$STORE" ]; then "$PYTHON" scripts/same_day.py keep --what hearing-lists --store "$STORE/today" --out "$HEARDIR" $sessions; fi
}
ask_stortinget_all() {
  local session
  if ! ls "$HEARDIR"/stortinget_hearing_list_*.jsonl > /dev/null 2>&1; then ask_hearing_lists || return 1; fi
  if ! ls "$CASES"/stortinget_law_cases_*.jsonl > /dev/null 2>&1; then ask_stortinget || return 1; fi
  session=$("$PYTHON" -c "import datetime; d = datetime.date.today(); y = d.year if d.month >= 10 else d.year - 1; print(f'{y - 1}-{y} {y}-{y + 1}')") || return 1
  session="${session##* }"
  once_a_day storting-budget "stortinget_decisions_$session.jsonl" "$MINDIR" "$session" "$PYTHON" -m stortinget session "$session" --out "$MINDIR"
  once_a_day storting-audits storting_audits.jsonl "$MINDIR" "" "$PYTHON" -m stortinget audits --out "$MINDIR"
}
beside stortinget ask_stortinget_all

# The ministries' 100 newest consultations, from the RSS feed regjeringen.no offers, in one request (issue #121). The owner
# said yes to the feed on 22 Dec 2026. The command reads the site's robots.txt first and asks for the feed only when that answers
# and does not close it. When the feed is not asked for, or does not answer, the site is published without those consultations and the page says so: the file is then empty, and the job does not fail.
# First comes the site's own list, with ministry and deadline, as a person saved it in a browser (issue #576): the newest file in
# the folder below, named by the day it was saved. The feed is asked for only when there is no such file or it cannot be read.
MINISTRY_LISTS="${OGL_MINISTRY_LISTS_DIR:-core/connectors/regjeringen/saved}"
ask_ministries() {
  if [ -s "$HEARDIR/consultation_feed.jsonl" ]; then return 0; fi
  local list fetched="$WORK/ministry-list"
  # Today's list when the site lets a program have it (robots.txt is read first), and else the newest one a person saved.
  rm -rf "$fetched"
  "$PYTHON" -m regjeringen fetch-list --out "$fetched" || true
  for list in "$(ls "$fetched"/????-??-??.csv 2> /dev/null | tail -n 1)" "$(ls "$MINISTRY_LISTS"/????-??-??.csv 2> /dev/null | tail -n 1)"; do
    if [ -n "$list" ] && "$PYTHON" -m regjeringen saved-list "$list" --saved-on "$(basename "$list" .csv)" --out "$HEARDIR"; then
      mv "$HEARDIR/consultation_list.jsonl" "$HEARDIR/consultation_feed.jsonl"
      return 0
    fi
  done
  if ! "$PYTHON" -m regjeringen consultation-feed --out "$HEARDIR"; then : > "$HEARDIR/consultation_feed.jsonl"; fi
}
beside ministries ask_ministries

# Brønnøysundregistrene's two registers and Felles datakatalog, one after the other: KOR asks the catalogue for its licence.
# Reporting forms and the legal basis each one states come from Oppgaveregisteret (two requests to its open API). The
# register's licence is not confirmed by the publisher, and the build carries the forms so marked.
# The reporting duties the state has put on kommuner come from Kommunalt rapporteringsregister (KOR): one request to its
# open API, one per body for its name, and one query for the licence. The connector marks the licence as verified only
# when Brønnøysundregistrene's own entry in Felles datakatalog states it in the same run.
# Felles datakatalog is asked for the services public bodies have registered (one query, a few seconds). Its dataset page
# states CC0; the contract does not mark it verified, and the owner decided on 20 Dec 2026 that the source is used and named.
# Set OGL_FORMS_DIR (oppgaveregisteret_forms.jsonl and oppgaveregisteret_legal_links.jsonl), OGL_KOR_DIR (kor_duties.jsonl
# and kor_legal_links.jsonl) or OGL_FDK_DIR (fdk_services.jsonl) to a folder that already holds the files to build without
# asking.
# Regel-IDE's open service catalogue (issue #209) is read in the same job, after the catalogue: one JSON-LD file from its
# repository, one request at a pinned commit, so a newer catalogue comes in only by a reviewed change to REGELIDE_COMMIT. The
# catalogue states NLOD 2.0 in its own data; the connector stops if it does not, and runs the CPSV-AP-NO SHACL gate. It is a
# machine proposal checked by an AI, and the build marks every row unreviewed. Set OGL_REGELIDE_DIR to a folder that already
# holds the connector's regelide_services.manifest.json to build without asking.
REGELIDE_COMMIT=1837e82729f4bf8b62116a049c8453366ac08971
# Its list of kommune services with the kommuner's forms (issue #866) is read from a newer commit: the repository's archive, one request, of
# which only the list and the kommuner's files are read. The owner said yes to using it on 26 December 2026.
REGELIDE_KOMMUNE_COMMIT=2f13f259a3f79addb7e60433ba91f0f9202ed41d
ask_registers() {
  if [ ! -s "$FORMS/oppgaveregisteret_forms.jsonl" ]; then from_source "Oppgaveregisteret" "$PYTHON" -m oppgaveregisteret forms --out "$FORMS" || return 1; fi
  if [ ! -s "$KORDIR/kor_duties.jsonl" ]; then from_source "Kommunalt rapporteringsregister (KOR)" "$PYTHON" -m kor duties --out "$KORDIR" || return 1; fi
  if [ ! -s "$FDKDIR/fdk_services.jsonl" ]; then from_source "Felles datakatalog" "$PYTHON" -m public_services fdk --out "$FDKDIR" || return 1; fi
  if [ ! -s "$RIDIR/regelide_services.manifest.json" ]; then from_source "Regel-IDE's service catalogue" "$PYTHON" -m public_services regelide --commit "$REGELIDE_COMMIT" --out "$RIDIR" || return 1; fi
  if [ ! -s "$RIDIR/regelide_kommune.manifest.json" ]; then from_source "Regel-IDE's list of kommune services" "$PYTHON" -m public_services regelide-kommune --commit "$REGELIDE_KOMMUNE_COMMIT" --out "$RIDIR" || return 1; fi
}
beside registers ask_registers

# SSB's open API gives the residents by age, the users KOSTRA counts, the kommuner's accounts for the latest year, and the
# whole country's spending on every KOSTRA function (issues #18 and #191). SSB states CC BY 4.0; the contract does not mark
# it verified, and the owner decided on 20 Dec 2026 that the source is used and named. Set OGL_SSB_DIR to a folder that
# already holds the ssb_*.jsonl files to build without asking SSB.
# When a table cannot be read, the figures an earlier build read are used, if they are at most two weeks old: the log says so, and the
# portal shows the day they were read (issue #547). With no such figures the build stops.
# Each of the six is asked for once a day in UTC, as for the ministries' pages above: a build by day takes what an earlier build got the same day, and
# only the nightly build always asks (issue #951). The log says how long SSB took to answer each.
# SSB answers 30 questions a minute from one address. So the six share a folder for the length of this build: a table more than one of them needs is
# asked for once, and they count the questions together. What one has asked for may be used by a later one, so all six say the time the first began.
ssb_once() {  # ssb_once COMMAND FILE: the figures of one ssb_pxweb command
  local began
  if [ -s "$SSBDIR/$2" ]; then return 0; fi
  if [ -n "$STORE" ] && [ -z "${INCOMING_HOOK_TITLE:-}${INCOMING_HOOK_URL:-}" ]; then
    if "$PYTHON" scripts/same_day.py take --what "ssb-$1" --store "$STORE/today" --out "$SSBDIR"; then return 0; fi
  fi
  began=$SECONDS
  from_source "SSB" "$PYTHON" -m ssb_pxweb "$1" --out "$SSBDIR" ${STORE:+--last-good "$STORE/ssb"} --shared "$SSBSHARED" --retrieved-at "$SSBASKED" || return 1
  echo "[ssb] $1: asked in $((SECONDS - began)) s"
  if [ -n "$STORE" ]; then "$PYTHON" scripts/same_day.py keep --what "ssb-$1" --store "$STORE/today" --out "$SSBDIR"; fi
}
ask_ssb() {
  local began kommuner=false SSBSHARED="$WORK/ssb-shared" SSBASKED
  rm -rf "$SSBSHARED"
  SSBASKED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  # Population has few and large questions. Between those with many it uses up less of what SSB allows in a minute, and the build waits less.
  if [ ! -s "$SSBDIR/ssb_kommune_accounts.jsonl" ]; then
    kommuner=true
    ssb_once accounts ssb_kommune_accounts.jsonl || return 1
  fi
  ssb_once function-totals ssb_kostra_function_totals.jsonl || return 1
  if [ "$kommuner" = true ]; then
    ssb_once population ssb_population_by_age.jsonl || return 1
    ssb_once service-users ssb_service_users.jsonl || return 1
  fi
  # What KOSTRA counts for a duty, per kommune (issue #233): five small queries. The build sets the figures beside the section
  # each bears on; the ties are unreviewed and the build holds them there.
  ssb_once duty-indicators ssb_duty_indicators.jsonl || return 1
  began=$SECONDS
  once_a_day state-services ssb_state_services.jsonl "$SSBDIR" "" "$PYTHON" -m ssb_pxweb state-services --out "$SSBDIR" ${STORE:+--last-good "$STORE/ssb"} --shared "$SSBSHARED" --retrieved-at "$SSBASKED"
  echo "[ssb] state-services: ready in $((SECONDS - began)) s"
}
beside ssb ask_ssb

# Helsedirektoratet's comments to each section (issue #191, #238): the rundskriv it publishes as a law "med kommentarer".
# The connector reads the sitemap and each chapter page, one at a time with a pause of three seconds (about two and a half
# minutes). The directorate states NLOD for its open data; the contract does not mark these pages verified (rule 6). The
# build id has the day they were read, which the portal shows, and not the time. Set OGL_HELSEDIR_DIR to a folder
# that already holds helsedirektoratet_commentaries.jsonl to build without asking.
# When a page cannot be read, also after two more tries, the comments an earlier build read are used, if they are at most two weeks
# old: the log says so, and the portal shows the day they were read. With no such comments the build stops.
# After them, the five pages of its guides that say what a service is (issue #454), at the same pace. They only put the
# directorate's words where the build has a text of its own, so a page that cannot be read does not stop the build: that
# service then keeps the other text, and the log says so.
ask_helsedirektoratet() {
  if [ ! -s "$HDDIR/helsedirektoratet_commentaries.jsonl" ]; then
    from_source "Helsedirektoratet" "$PYTHON" -m helsedirektoratet commentaries --out "$HDDIR" --cache "$WORK/helsedirektoratet-cache" \
      ${STORE:+--last-good "$STORE/helsedirektoratet"} || return 1
  fi
  if [ ! -s "$HDDIR/helsedirektoratet_guides.jsonl" ]; then
    "$PYTHON" -m helsedirektoratet guides --out "$HDDIR" --cache "$WORK/helsedirektoratet-cache" || echo "[guides] not every page of Helsedirektoratet's guides could be read: those services keep the text the build has"
  fi
}
beside helsedirektoratet ask_helsedirektoratet

# What a kommune should see coming (issue #636): today its own answers to DSB's survey on preparedness, one request for one
# workbook. A source that cannot be read is named in the log and left out, and the site is published without it.
# Set OGL_OUTLOOK_DIR to a folder that already holds the outlook_*.json files to build without asking.
OUTLOOKDIR="${OGL_OUTLOOK_DIR:-$WORK/outlook}"
ask_outlook() {
  if ls "$OUTLOOKDIR"/outlook_*.json > /dev/null 2>&1; then return 0; fi
  "$PYTHON" -m kommune_outlook all --out "$OUTLOOKDIR" || echo "[outlook] not every source could be read: the kommune pages go out without it"
}
beside outlook ask_outlook

# The sources' own words for the facts in the AI summaries that say where the words stand (issue #669): about ten pages and files, each asked for
# once, and again only after six days (OGL_KEPT_DIR). A source that does not answer stops nothing: the page says that its words are missing.
# Set OGL_FACT_WORDS to a file that is already made to build without asking.
FACTWORDS="${OGL_FACT_WORDS:-$WORK/fact_words.jsonl}"
ask_fact_words() {
  if [ -n "${OGL_FACT_WORDS:-}" ]; then return 0; fi
  rm -f "$FACTWORDS"
  "$PYTHON" scripts/fact_words.py --out "$FACTWORDS" || echo "[words] not every source gave its words: those facts say so on the page"
}
beside fact_words ask_fact_words

# Oil, gas, electricity, fish and minerals year by year, with the publishers' own forecasts (issue #1120): norskpetroleum.no (four pages), NVE (two pages and a workbook),
# Statnett (a page and a workbook), Fiskeridirektoratet (a page and three tables) and Direktoratet for mineralforvaltning (a page and a file), once a day. NVE's robots.txt asks for 20 seconds between two questions, so it takes about 100 seconds, beside the rest. SSB's part
# is asked for in SSB's own job. A source that does not answer stops nothing: the page says that its figures were not read.
# Set OGL_REFERENCE_DIR to a folder that already holds reference_series.jsonl to build without asking.
REFDIR="${OGL_REFERENCE_DIR:-$WORK/reference}"
mkdir -p "$REFDIR"
ask_reference() {
  local ABSENT="[reference] none of the sites could be read: the page has only SSB's figures"
  once_a_day reference-series reference_series.jsonl "$REFDIR" "" "$PYTHON" -m reference_series read --out "$REFDIR"
}
beside reference ask_reference

KVDIR="${OGL_KARTVERKET_DIR:-$WORK/kartverket}"
mkdir -p "$KVDIR"
ask_kartverket() {  # never stops the build: see the step that waits for it
  if [ -s "$KVDIR/kommunegrenser.json" ]; then return 0; fi
  "$PYTHON" -m kartverket boundaries --out "$KVDIR" || rm -f "$KVDIR/kommunegrenser.json"
}
beside kartverket ask_kartverket

step "Lovdata's packs"
for pack in gjeldende-lover gjeldende-sentrale-forskrifter; do
  if [ ! -s "$PACKS/$pack.tar.bz2" ]; then
    from_source "Lovdata's pack $pack" curl -fsSL --retry 3 -o "$PACKS/$pack.tar.bz2" "https://api.lovdata.no/v1/publicData/get/$pack.tar.bz2"
  fi
  sha256sum "$PACKS/$pack.tar.bz2"
done

# What is made from the packs and the lists that are asked for, and from nothing else, is made beside the law graph: none of it needs the graph, and
# Netlify stops a build that runs too long (issue #900). Each job does one thing at a time. What a job is about, and where its sources come from, is
# said at the step that waits for it, which stops the script when the job failed and shows its words. A step that reads the whole graph into memory is not started here.
LTI="${OGL_LOVTIDEND_DIR:-$WORK/lovtidend}"
LEXDIR="${OGL_LEXIFINA_DIR:-${STORE:+$STORE/lexifina}}"
LEXDIR="${LEXDIR:-$WORK/lexifina}"
mkdir -p "$LTI" "$WORK/form-links" "$WORK/kor-links" "$WORK/origin" "$WORK/law-changes" "$WORK/local-regulations" "$WORK/repeals"
fetch_lovtidend() {
  local pack
  if ! ls "$LTI"/lovtidend-avd1-*.tar.bz2 > /dev/null 2>&1; then
    from_source "Lovdata's list of packs" curl -fsSL --retry 3 -o "$WORK/lovdata-list.json" "https://api.lovdata.no/v1/publicData/list"
    for pack in $("$PYTHON" -c "import json, re, sys; print(' '.join(f['filename'] for f in json.load(open(sys.argv[1])) if re.fullmatch(r'lovtidend-avd1-[0-9-]+\.tar\.bz2', f['filename'])))" "$WORK/lovdata-list.json"); do
      from_source "Lovdata's pack $pack" curl -fsSL --retry 3 -o "$LTI/$pack" "https://api.lovdata.no/v1/publicData/get/$pack"
    done
  fi
  if ! ls "$LTI"/lovtidend-avd2-*.tar.bz2 > /dev/null 2>&1; then
    [ -s "$WORK/lovdata-list.json" ] || from_source "Lovdata's list of packs" curl -fsSL --retry 3 -o "$WORK/lovdata-list.json" "https://api.lovdata.no/v1/publicData/list"
    for pack in $("$PYTHON" -c "import json, re, sys; print(' '.join(f['filename'] for f in json.load(open(sys.argv[1])) if re.fullmatch(r'lovtidend-avd2-[0-9-]+\.tar\.bz2', f['filename'])))" "$WORK/lovdata-list.json"); do
      from_source "Lovdata's pack $pack" curl -fsSL --retry 3 -o "$LTI/$pack" "https://api.lovdata.no/v1/publicData/get/$pack"
    done
  fi
}
step "Norsk Lovtidend's packs"
fetch_lovtidend
lovtidend_packs=()
for pack in "$LTI"/lovtidend-avd1-*.tar.bz2; do lovtidend_packs+=(--pack "$pack"); done
local_packs=()
for pack in "$LTI"/lovtidend-avd2-*.tar.bz2; do local_packs+=(--pack "$pack"); done
read_lovtidend() {
  stored repeals --out "$WORK/repeals" -- -m lovtidend repeals "${lovtidend_packs[@]}" --out "$WORK/repeals"
  stored law-origin --out "$WORK/origin" -- -m lovtidend origin "${lovtidend_packs[@]}" --out "$WORK/origin"
  stored law-changes --out "$WORK/law-changes" -- -m lovtidend changes "${lovtidend_packs[@]}" --out "$WORK/law-changes"
}
beside lovtidend read_lovtidend
read_lovtidend_too() {
  # The regulations in the same packs that set a law in force (issue #283): Lovdata's field in the pack of current laws can
  # lag behind them.
  stored in-force --out "$WORK/in-force" -- -m lovtidend in-force "${lovtidend_packs[@]}" --out "$WORK/in-force"
  stored local-regulations --out "$WORK/local-regulations" -- -m lovtidend local "${local_packs[@]}" --out "$WORK/local-regulations"
}
beside lovtidend_too read_lovtidend_too
rm -rf "$WORK/earlier-law" && mkdir -p "$WORK/earlier-law"
read_lexifina() {  # never stops the build
  "$PYTHON" -m lexifina fetch --out "$LEXDIR" \
    && stored earlier-law --out "$WORK/earlier-law" -- -m lexifina check --versions "$LEXDIR/lexifina_versions.jsonl" --laws "$PACKS/gjeldende-lover.tar.bz2" \
      "${lovtidend_packs[@]}" --out "$WORK/earlier-law" || rm -f "$WORK/earlier-law/earlier_law_versions.json"
}
beside lexifina read_lexifina

step "law graph"
stored law-graph --out "$WORK/corpus_graph.json" -- core/agents/law_graph_agent/benchmarks/build_corpus_graph.py \
  --laws "$PACKS/gjeldende-lover.tar.bz2" --forskrifter "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2" \
  --out "$WORK/corpus_graph.json" > "$WORK/graph.log"  # in as many processes as there are cores; not said here, as the store compares the command
tail -n 12 "$WORK/graph.log"

# The legal bases of the forms and of the duties in KOR are looked up in the packs beside the steps that need the graph.
wait_for registers "Oppgaveregisteret, KOR, Felles datakatalog or Regel-IDE"
make_links() {
  stored form-links --out "$WORK/form-links/service_law_links_asserted.jsonl" -- core/ontology/lab/run_asserted.py "$FORMS/oppgaveregisteret_legal_links.jsonl" \
    "$PACKS/gjeldende-lover.tar.bz2" "$WORK/form-links" "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2"
  stored kor-links --out "$WORK/kor-links/service_law_links_asserted.jsonl" -- core/ontology/lab/run_asserted.py "$KORDIR/kor_legal_links.jsonl" \
    "$PACKS/gjeldende-lover.tar.bz2" "$WORK/kor-links" "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2"
}
beside links make_links

# What the forms ask (issue #910): the open definitions of the apps in Altinn that Felles datakatalog and Oppgaveregisteret name, for the previews in
# the catalogue of solutions. Some 140 apps, eight at a time, 67 seconds on that day; it starts when both lists are there and is waited for before the
# build. The owner said yes to these lines on 27 December 2026, for about two minutes at most. It never stops the build and is ended after two minutes: the page then says that the
# previews were not fetched. A build by day takes what an earlier build got the same day. Set OGL_FORM_DEFINITIONS_DIR to a folder that holds altinn_forms.jsonl to build without asking.
ask_form_definitions() {
  local ABSENT="[previews] the forms' definitions could not be read: the catalogue of solutions says that the previews were not fetched"
  once_a_day form-definitions altinn_forms.jsonl "$FORMDEFDIR" "" timeout 120 "$PYTHON" -m altinn_resources forms \
    --services "$FDKDIR/fdk_services.jsonl" --register "$FORMS/oppgaveregisteret_forms.jsonl" --out "$FORMDEFDIR"
}
beside form_definitions ask_form_definitions

# The suites run on two pinned packs. These are the packs of tonight, so the checks that must hold for any packs are
# run on the graph here, before anything is made from it (stops here if one fails).
step "is the graph sound"
"$PYTHON" scripts/check_graph.py "$WORK/corpus_graph.json"

# Candidate sections that may put a duty on a kommune: this project's own reader, run on the graph just made. Every row
# is unreviewed and the build holds it there.
step "duty candidates (this project's reader, on the graph)"
stored duties --out "$WORK/duties" -- -m ogl_ontology.duties "$WORK/corpus_graph.json" --out "$WORK/duties" > "$WORK/duties.log"
wc -l "$WORK/duties/kommune_duty_sections.jsonl"

# Where each act came from: the proposal, the committee's recommendation and Stortinget's law decision, as Lovdata's
# header in Norsk Lovtidend names them. The packs of Lovtidend avd. I are Lovdata's open data; which files there are is
# read from Lovdata's own list, since the file for the years behind us changes its name at each new year. Lovdata's
# list names no licence for these files; the build carries them with licence_verified false, and the owner decided on
# 20 Dec 2026 that the source is used and named. If the packs cannot be read the script stops here and the live site
# stays as it is. Set OGL_LOVTIDEND_DIR to a folder that already holds the packs to build without fetching them.
step "Norsk Lovtidend: where each act came from"
wait_for lovtidend "Norsk Lovtidend"
wait_for lovtidend_too "Norsk Lovtidend"
wc -l "$WORK/origin/law_origin.jsonl"

# The sections each act marks, in its own text, as ones it changes (issue #206): the same packs, read again, nothing fetched. The
# build looks each marked section up in tonight's law, adds to a section's history an act the note under it leaves out, and reads
# from this manifest the year from which every act marks its changes. If a check of the connector fails the script stops here.
step "Norsk Lovtidend: the sections each act marks as changed"
wc -l "$WORK/law-changes/law_changes.jsonl"

# The local regulations (issue #276): Norsk Lovtidend avd. II, what kommuner, fylkeskommuner and regional state bodies make
# under a law, each with the list of legal bases its header gives. The packs are read the same way as avd. I, from
# Lovdata's own list, and carried with licence_verified false; the owner said on 26 Dec 2026 yes to these packs from api.lovdata.no. If
# the packs cannot be read the script stops here and the live site stays as it is. OGL_LOVTIDEND_DIR may hold them too.
step "Norsk Lovtidend avd. II: local regulations"
wc -l "$WORK/local-regulations/local_regulations.jsonl"

# What the sections of 29 laws said on earlier days (issues #556 and #578): the versions Lexifina has put together from the same packs, from its open
# repository norway-law (its own work CC0 1.0, as its README states). About six thousand small files are asked for at raw.githubusercontent.com, each at a fixed
# commit, and kept in the store, so they are asked for once. Each is held against the act in the packs above. The owner said yes to this source on
# 26 Dec 2026. They stand beside the build and are no part of it: when they cannot be read or do not pass, the site is published without them.
# Set OGL_LEXIFINA_DIR to a folder that already holds lexifina_versions.jsonl to build without asking.
step "what sections said on earlier days (Lexifina, held against Norsk Lovtidend)"
wait_for lexifina "Lexifina's versions"
earlier_law=()
if [ -s "$WORK/earlier-law/earlier_law_versions.json" ]; then
  earlier_law=(--earlier-law-versions "$WORK/earlier-law/earlier_law_versions.json")
else
  tail -n 5 "$WORK/lexifina.log" >&2
  echo "NO EARLIER LAW VERSIONS in this build: Lexifina's could not be read or did not pass the check" >&2
fi

# The laws and regulations each act says it repeals whole (issues #554 and #559): the same packs again, nothing fetched. With them the
# build lists references in current law to provisions that are gone, as possible faults for anyone to check with proof.
step "Norsk Lovtidend: what each act repeals"
wc -l "$WORK/repeals/repeals.jsonl"

# Users and cost of service areas (issue #18), with SSB's figures asked for above. This project's own links from a section to a
# service area are looked up in tonight's pack of laws, and the accounts are put on the lines of cost. The links are
# unreviewed and the build holds them there.
step "users and cost of service areas (SSB)"
mkdir -p "$WORK/service-areas"
wait_for ssb "SSB's figures"
grep -E "^\[ssb\]|^\[store\] (ssb-|state-services)" "$WORK/ssb.log" 2> /dev/null || true  # how long SSB took, and what an earlier build of the day had
if [ -f "$WORK/ssb.log" ]; then grep '^\[figures\]' "$WORK/ssb.log" || true; fi
stored service-area-links --out "$WORK/service-areas/group_links.jsonl" --out "$WORK/service-areas/kommune_user_groups.jsonl" -- core/ontology/lab/run_kommune_groups.py --population "$SSBDIR/ssb_population_by_age.jsonl" --users "$SSBDIR/ssb_service_users.jsonl" \
  --laws-pack "$PACKS/gjeldende-lover.tar.bz2" --out "$WORK/service-areas" > "$WORK/service-area-links.log"
stored service-area-costs --out "$WORK/service-areas/kommune_service_costs.jsonl" -- core/ontology/lab/run_kommune_costs.py --accounts "$SSBDIR/ssb_kommune_accounts.jsonl" --profiles "$WORK/service-areas/kommune_user_groups.jsonl" \
  --users "$SSBDIR/ssb_service_users.jsonl" --out "$WORK/service-areas" > "$WORK/service-area-costs.log"
wc -l "$WORK/service-areas/group_links.jsonl" "$WORK/service-areas/kommune_service_costs.jsonl"

# Services (issue #23). The list of the services of kommuner is a model's draft (issue #495), checked against tonight's graph: a
# section it names that is no longer there under that number gives exit code 1 and is kept in the build as "not in the
# build", never as repealed, so the script goes on. The services of Felles datakatalog were asked for above.
step "services: the project's draft for kommuner, and Felles datakatalog"
mkdir -p "$WORK/service-types"
stored service-types --out "$WORK/service-types" -- -m ogl_ontology.services "$WORK/corpus_graph.json" --model-drafts core/publish/drafts/service_types.jsonl --out "$WORK/service-types" > "$WORK/service-types.log" || [ $? -eq 1 ]
wc -l "$WORK/service-types/service_types.jsonl" "$FDKDIR/fdk_services.jsonl" "$RIDIR/regelide_services.jsonl" "$RIDIR/regelide_legal_links.jsonl" "$RIDIR/regelide_kommune_services.jsonl" "$RIDIR/regelide_kommune_forms.jsonl"

# Reporting forms and the legal basis each one states (Oppgaveregisteret, asked above), and each basis looked up in the two packs.
step "reporting forms (Oppgaveregisteret)"
wait_for links "The legal bases of the forms and of the duties in KOR"
wc -l "$FORMS/oppgaveregisteret_forms.jsonl" "$WORK/form-links/service_law_links_asserted.jsonl"

# The reporting duties the state has put on kommuner (KOR, asked above), and each basis looked up in the same way.
step "reporting duties on kommuner (KOR)"
wc -l "$KORDIR/kor_duties.jsonl" "$WORK/kor-links/service_law_links_asserted.jsonl"

# The last step that can come from the store is done: how many did, in one line of the log.
reused=$(grep -c '^reused ' "$WORK/store-tally" || true)
steps=$(wc -l < "$WORK/store-tally" | tr -d ' ')
echo "[store] reused $reused of $steps steps"

step "Helsedirektoratet's comments to sections (waiting for them)"
wait_for helsedirektoratet "Helsedirektoratet's comments"
wc -l "$HDDIR/helsedirektoratet_commentaries.jsonl"
if [ -f "$WORK/helsedirektoratet.log" ]; then grep '^\[\(comments\|guides\)\]' "$WORK/helsedirektoratet.log" || true; fi
guides=()
[ ! -s "$HDDIR/helsedirektoratet_guides.jsonl" ] || guides+=(--service-guides "$HDDIR/helsedirektoratet_guides.jsonl")

# The documents of Udir, Nav and Bufdir that name sections (issue #152). The build asks none of these sites for anything: a
# weekly workflow (.github/workflows/publisher-documents.yml) reads them and keeps the result on a release of this
# repository, and this step fetches that one file, checks its size and checksums, and says how old each source is. A
# source that is not in it is left out of the build, and the log says so. A copy that is not there, cannot be fetched or
# is not whole stops the script, and the live site stays as it is; OGL_PUBLISHERS_OPTIONAL=1 lets one build go on with none. Set OGL_PUBLISHERS_DIR to a folder that
# already holds the .jsonl files to build without fetching the copy.
step "the documents of Udir, Nav and Bufdir (the stored copy)"
PUBLISHERS="${OGL_PUBLISHERS_DIR:-$WORK/publishers}"
if [ -z "${OGL_PUBLISHERS_DIR:-}" ]; then
  "$PYTHON" scripts/publisher_documents.py read --out "$PUBLISHERS" ${OGL_PUBLISHERS_ADDRESS:+--address "$OGL_PUBLISHERS_ADDRESS"}
fi
publishers=()
[ ! -s "$PUBLISHERS/udir_guidance.jsonl" ] || publishers+=(--udir-guidance "$PUBLISHERS/udir_guidance.jsonl")
[ ! -s "$PUBLISHERS/nav_guides.jsonl" ] || publishers+=(--nav-guides "$PUBLISHERS/nav_guides.jsonl")
[ ! -s "$PUBLISHERS/nav_statements.jsonl" ] || publishers+=(--nav-statements "$PUBLISHERS/nav_statements.jsonl")
[ ! -s "$PUBLISHERS/bufdir_documents.jsonl" ] || publishers+=(--bufdir-documents "$PUBLISHERS/bufdir_documents.jsonl")
[ ! -s "$PUBLISHERS/bufdir_statements.jsonl" ] || publishers+=(--bufdir-statements "$PUBLISHERS/bufdir_statements.jsonl")
[ ! -s "$PUBLISHERS/storting_recommendations.jsonl" ] || publishers+=(--recommendations "$PUBLISHERS/storting_recommendations.jsonl")
[ ! -s "$PUBLISHERS/court_decisions.jsonl" ] || publishers+=(--court-decisions "$PUBLISHERS/court_decisions.jsonl")
[ ! -s "$PUBLISHERS/bill_remarks.jsonl" ] || publishers+=(--bill-remarks "$PUBLISHERS/bill_remarks.jsonl")
[ ! -s "$PUBLISHERS/eu_new_acts.jsonl" ] || publishers+=(--eu-new-acts "$PUBLISHERS/eu_new_acts.jsonl")
echo "$((${#publishers[@]} / 2)) of 9 sources go into the build"

# What the outside links answered when they were last asked (issue #424). The build asks none of them: a weekly workflow
# (.github/workflows/link-status.yml) does, and keeps one file on a release of this repository, which this step fetches.
# An answer more than three weeks old is not used. With no file, or one that cannot be fetched or is not whole, the build
# says nothing of its links and its log says so: the check only adds marks, and a day without them is better than a day
# without new law data. However many links are dead, the build goes on.
# Set OGL_LINKS_DIR to a folder that already holds link_status.jsonl to build without fetching it.
step "what the outside links answered (the stored check)"
LINKS="${OGL_LINKS_DIR:-$WORK/links}"
if [ -z "${OGL_LINKS_DIR:-}" ]; then
  "$PYTHON" scripts/link_status.py read --out "$LINKS" || echo "NO LINK CHECK IN THIS BUILD: the stored copy could not be read, so no link is marked" >&2
fi
links=()
[ ! -s "$LINKS/link_status.jsonl" ] || links+=(--link-status "$LINKS/link_status.jsonl")

# How often the graph is right (issue #198). The count was made once on a drawn sample and is kept in the repository with
# the graph's answer of that day; this puts them side by side. It reads no pack and fetches nothing.
step "how often the graph is right (the count kept in the repository)"
"$PYTHON" core/ontology/lab/run_graph_accuracy.py result --out "$WORK/graph_accuracy.json" > "$WORK/graph-accuracy.log"

# The law cases asked for at the start.
step "Stortinget's hearings and law cases, and the ministries' consultations (waiting for them)"
wait_for stortinget "Stortinget's hearings and law cases"
if [ -f "$WORK/stortinget.log" ]; then grep '^\[store\]' "$WORK/stortinget.log" || true; fi
wait_for ministries "The ministries' consultations"
if [ ! -s "$HEARDIR/consultation_feed.jsonl" ]; then
  tail -n 5 "$WORK/ministries.log" >&2
  echo "The feed of regjeringen.no was not read (the lines above say why): the page goes out without the ministries' consultations" >&2
fi
wait_for dfo "The state budget (DFØ)"
ministries=()
if [ -s "$MINDIR/state_budget_lines.jsonl" ]; then
  ministries+=(--state-budget "$MINDIR/state_budget_lines.jsonl")
  # Stortinget's decisions name no ministry, so the build takes them only beside DFØ's file.
  for file in "$MINDIR"/stortinget_decisions_*.jsonl; do [ ! -s "$file" ] || ministries+=(--storting-budget "$file"); done
fi
[ ! -s "$MINDIR/storting_audits.jsonl" ] || ministries+=(--storting-audits "$MINDIR/storting_audits.jsonl")
[ ! -s "$SSBDIR/ssb_state_services.jsonl" ] || ministries+=(--state-services "$SSBDIR/ssb_state_services.jsonl")
for log in dfo stortinget ssb; do if [ -f "$WORK/$log.log" ]; then grep '^\[ministries\]' "$WORK/$log.log" >&2 || true; fi; done
cat "$HEARDIR"/stortinget_hearing_list_*.jsonl > "$WORK/storting_hearings.jsonl"
wc -l "$WORK/storting_hearings.jsonl" "$HEARDIR/consultation_feed.jsonl"
cat "$CASES"/stortinget_law_cases_*.jsonl > "$WORK/storting_law_cases.jsonl"
wc -l "$WORK/storting_law_cases.jsonl"

# No time of tonight's fetching goes into the build: the same packs and the same code then give the same build id and the
# same files, byte for byte, so a night when Lovdata changed nothing publishes nothing new. The day the stored copy was
# read from the publishers does go in, since the portal shows it; it changes once a week. So does the day Stortinget was read,
# so two builds of different days have different ids. When the law data is from is read from the packs themselves.

# The texts a language model wrote before the build, joined to the one file the build takes: what each service is (issue #450),
# the decision sheets (issue #464), the briefs for a kommune (issue #160) and the list of services (issue #495). They are
# sources in the repository, and no model is called. Each text is let in by its gate or left out; what is wrong in a decision
# sheet or a service itself stops the build. A new file of drafts is added to this line.
# The duty finds (issues #327, #375) and what circulars ask of a kommune (issue #152) go to the build as files of their own, so that each table names the file its rows are from.
awk 1 core/ontology/ogl_ontology/services/data/service_type_model_drafts.jsonl core/publish/drafts/model_drafts.jsonl core/publish/drafts/service_types.jsonl core/publish/drafts/section_service_ties.jsonl core/publish/drafts/service_count_ties.jsonl core/publish/drafts/appeal_rules.jsonl core/publish/drafts/grant_change_ties.jsonl > "$WORK/model_drafts.jsonl"

step "build (stops here if a hard check fails)"
wait_for outlook "What a kommune should see coming"
if [ -f "$WORK/outlook.log" ]; then grep '^\[outlook\]' "$WORK/outlook.log" || true; fi
outlook=()
wait_for fact_words "The sources' own words for the facts in the summaries"
if [ -f "$WORK/fact_words.log" ]; then grep '^\[words\]' "$WORK/fact_words.log" || true; fi
fact_words=()
wait_for reference "The reference series"
if [ -f "$WORK/reference.log" ]; then grep '^\[reference\]' "$WORK/reference.log" || true; fi
reference=()
[ ! -s "$REFDIR/reference_series.jsonl" ] || reference=(--reference-series "$REFDIR/reference_series.jsonl")
[ ! -s "$FACTWORDS" ] || fact_words=(--fact-words "$FACTWORDS")
wait_for form_definitions "The forms' definitions"
if [ -f "$WORK/form_definitions.log" ]; then grep '^\[previews\]' "$WORK/form_definitions.log" || true; fi
previews=()
[ ! -s "$FORMDEFDIR/altinn_forms.jsonl" ] || previews+=(--form-definitions "$FORMDEFDIR/altinn_forms.jsonl")
for file in "$OUTLOOKDIR"/outlook_*.json; do [ ! -s "$file" ] || outlook+=(--kommune-outlook "$file"); done
rm -rf "$WORK/builds" "$WORK/served" dist
"$PYTHON" -m ogl_publish build --corpus-graph "$WORK/corpus_graph.json" \
  --laws "$PACKS/gjeldende-lover.tar.bz2" --forskrifter "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2" \
  --forms "$FORMS/oppgaveregisteret_forms.jsonl" --form-links "$WORK/form-links/service_law_links_asserted.jsonl" \
  --duties "$WORK/duties/kommune_duty_sections.jsonl" \
  --kor-duties "$KORDIR/kor_duties.jsonl" --kor-links "$WORK/kor-links/service_law_links_asserted.jsonl" \
  --law-origin "$WORK/origin/law_origin.jsonl" --law-changes "$WORK/law-changes/law_changes.jsonl" --law-cases "$WORK/storting_law_cases.jsonl" \
  --storting-hearings "$WORK/storting_hearings.jsonl" --ministry-consultations "$HEARDIR/consultation_feed.jsonl" \
  --in-force-decrees "$WORK/in-force/in_force_decrees.jsonl" \
  --local-regulations "$WORK/local-regulations/local_regulations.jsonl" \
  --repeals "$WORK/repeals/repeals.jsonl" --reference-checks core/publish/checks/outdated_references.jsonl \
  --service-area-links "$WORK/service-areas/group_links.jsonl" --kommune-costs "$WORK/service-areas/kommune_service_costs.jsonl" \
  --service-types "$WORK/service-types/service_types.jsonl" --catalogue-services "$FDKDIR/fdk_services.jsonl" \
  ${guides[@]+"${guides[@]}"} ${ministries[@]+"${ministries[@]}"} ${previews[@]+"${previews[@]}"} \
  --kostra-functions "$SSBDIR/ssb_kostra_function_totals.jsonl" --kostra-indicators "$SSBDIR/ssb_duty_indicators.jsonl" \
  --rundskriv-comments "$HDDIR/helsedirektoratet_commentaries.jsonl" \
  --regelide "$RIDIR/regelide_services.manifest.json" --regelide-kommune "$RIDIR/regelide_kommune.manifest.json" \
  --model-drafts "$WORK/model_drafts.jsonl" \
  --model-drafts core/publish/drafts/duty_finds.jsonl \
  --model-drafts core/publish/drafts/circular_requirements.jsonl \
  --model-drafts core/publish/drafts/duty_services.jsonl \
  --model-drafts core/publish/drafts/rule_faults.jsonl \
  --model-drafts core/publish/drafts/laws_in_english.jsonl \
  ${publishers[@]+"${publishers[@]}"} \
  ${links[@]+"${links[@]}"} \
  ${outlook[@]+"${outlook[@]}"} \
  ${fact_words[@]+"${fact_words[@]}"} \
  ${reference[@]+"${reference[@]}"} \
  --graph-accuracy "$WORK/graph_accuracy.json" \
  --out "$WORK/builds" --publish
build=$("$PYTHON" -c "import json; print(json.load(open('$WORK/builds/current.json'))['build_id'])")

# The outline of every kommune from Kartverket (issues #160 and #318), so that the page can find the reader's kommune from
# the place. About 70 seconds, four requests at a time. It is a map beside the build and no part of it, so if Kartverket
# cannot be read, and an earlier build left none in OGL_KEPT_DIR (issue #1071), the site is published without it and the page does not show the button. The owner said yes to these lines
# on 22 Dec 2026. Set OGL_KARTVERKET_DIR to a folder that already holds kommunegrenser.json to build without asking.
step "kommune boundaries (Kartverket)"
borders=()
wait_for kartverket "Kartverket's boundaries"
if [ -s "$KVDIR/kommunegrenser.json" ]; then
  borders=(--kommune-borders "$KVDIR/kommunegrenser.json")
  wc -c "$KVDIR/kommunegrenser.json"
  grep '^\[kartverket\]' "$WORK/kartverket.log" 2> /dev/null || true  # the day they were read, when it was an earlier run that read them
else
  tail -n 5 "$WORK/kartverket.log"
  rm -f "$KVDIR/kommunegrenser.json"
  echo "Kartverket's boundaries could not be read: the page goes out without the button that finds the kommune" >&2
fi

step "plain files"
"$PYTHON" -m ogl_publish load "$WORK/builds/$build" --out "$WORK/served"

fi  # end of the data part

if [ -n "${OGL_KEEP_DATA:-}" ]; then
  step "keep the data (no pages are made)"
  "$PYTHON" scripts/portal_data.py keep --out "$OGL_KEEP_DATA" --database "$WORK/served/$build.sqlite" --made-at "$data_made_at" \
    --laws "$PACKS/gjeldende-lover.tar.bz2" --forskrifter "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2" \
    ${borders[@]+--borders "${borders[1]}"} ${earlier_law[@]+--earlier-law "${earlier_law[1]}"}
  exit 0
fi

# The schools and nursing homes in the hazard zones (issue #769), read once a week by the workflow hazard-map. It is a map beside the build and no
# part of it: when the file is not there, is too old or cannot be read, the site is published without it and the page says so.
step "the hazard map from the weekly job"
hazards=()
HAZARDDIR="${OGL_HAZARD_MAP_DIR:-$WORK/hazard-map}"
if [ ! -s "$HAZARDDIR/hazard_map.jsonl.gz" ]; then "$PYTHON" -m hazard_map read --out "$HAZARDDIR" || echo "NO HAZARD MAP in this build."; fi
if [ -s "$HAZARDDIR/hazard_map.jsonl.gz" ]; then hazards=(--hazard-map "$HAZARDDIR/hazard_map.jsonl.gz"); fi

# What the new surfaces at /tvilling/ show from sources outside the build (issue #1153), read once a month by the workflow tvilling-pack. It is no part
# of the build: when it is not there, is too old or cannot be read, the site is published without it and the page says what is missing.
step "the pack for /tvilling/ from the monthly job"
surfaces=()
TVILLINGDIR="${OGL_TVILLING_PACK_DIR:-$WORK/tvilling-pack}"
if [ ! -s "$TVILLINGDIR/pack.json" ]; then "$PYTHON" -m tvilling_pack read --out "$TVILLINGDIR" || echo "NO PACK FOR /tvilling/ in this build."; fi
if [ -s "$TVILLINGDIR/pack.json" ]; then surfaces=(--tvilling-pack "$TVILLINGDIR"); fi

# Has the new build quietly lost something that the live one has? The live site's own files are fetched and compared.
# OGL_LIVE_URL is the site that is live; on Netlify that is URL. With no address (a build on a desk) there is nothing
# to compare with and the script goes on. With an address, a build that could not be compared is stopped, unless
# OGL_FIRST_BUILD=1 says this is the first build to a new site.
# When the portal's own domain does not answer (issue #729), the live site is read at this Netlify address of the same site
# instead: the branch address of main. The older forvaltningstvilling.netlify.app forwards to the domain, so it would not help.
step "against the build that is live (stops here if much is gone)"
LIVE="${OGL_LIVE_URL:-${URL:-}}"
rm -rf "$WORK/live" && mkdir -p "$WORK/live"
live_why=""  # why the live build.json could not be fetched, a clause for each address that was tried
if [ -n "$LIVE" ]; then
  fetch_live() { curl -fsSL --connect-timeout 20 --max-time 300 --retry 2 -o "$WORK/live/${1##*/}" "$1"; }
  if ! said=$(fetch_live "$LIVE/data/build.json" 2>&1); then
    live_why="$LIVE/data/build.json (${said##*$'\n'})"
    if [ "${LIVE%/}" = "https://forvaltningstvilling.no" ]; then
      LIVE="https://main--forvaltningstvilling.netlify.app"
      if said=$(fetch_live "$LIVE/data/build.json" 2>&1); then
        echo "could not fetch $live_why; the live site is read at $LIVE instead" >&2
        live_why=""
      else
        live_why="$live_why, nor $LIVE/data/build.json (${said##*$'\n'})"
      fi
    fi
  fi
  [ -z "$live_why" ] || rm -f "$WORK/live/build.json"
  fetch_live "$LIVE/data/section_ids.txt" || rm -f "$WORK/live/section_ids.txt"
  fetch_live "$LIVE/data/decision_sheets.json" || rm -f "$WORK/live/decision_sheets.json"
fi
"$PYTHON" scripts/check_against_live.py "$WORK/served/$build.sqlite" "$WORK/live" "$LIVE" --packs "$PACKS" || {
  code=$?
  [ -z "$live_why" ] || echo "the live site could not be read: could not fetch $live_why" >&2
  exit "$code"
}

# A decision sheet whose cited sections read otherwise is left out of the build (issue #520). A deploy preview stops when it loses
# one that is live, so the pull request that changed how the law is read shows it. The build of the live site only warns: there it
# may be Lovdata that changed the law, and new law must not wait for a sheet. Netlify says in CONTEXT which of the two this is.
step "the decision sheets (a deploy preview stops here if it loses one that is live)"
stop=()
if [ "${CONTEXT:-}" = "deploy-preview" ]; then stop=(--stop); fi
"$PYTHON" scripts/decision_sheets.py check "$WORK/served/$build.sqlite" "$WORK/live" ${stop[@]+"${stop[@]}"}

# What a section said before it changed (issue #466). Lovdata's packs hold only the law as it stands, so the wording that is
# about to go is read from the site that is live and carried over into the new folder. The first time it begins empty, and
# says so. When the live site has a history and it cannot be read after some tries, the script stops here with the reason in
# one line, and the live site stays as it is with what it has kept.
step "the earlier wordings of sections (stops here if the live site's cannot be read)"
first=()
if [ "${OGL_FIRST_BUILD:-}" = "1" ]; then first=(--first); fi
"$PYTHON" -m ogl_publish history "$WORK/served/$build.sqlite" --laws "$PACKS/gjeldende-lover.tar.bz2" --forskrifter "$PACKS/gjeldende-sentrale-forskrifter.tar.bz2" \
  --live "$LIVE" ${first[@]+"${first[@]}"} --out "$WORK/section_history.json"

# The feeds of last changes need the address the folder is served at. On Netlify that is URL, the main site's address;
# OGL_SITE_URL says it elsewhere. With neither there is no feed, and the page shows no link to one.
SITE_URL="${OGL_SITE_URL:-${URL:-}}"
"$PYTHON" -m ogl_publish export "$WORK/served/$build.sqlite" --out dist --site site/portal --section-history "$WORK/section_history.json" ${SITE_URL:+--site-url "$SITE_URL"} ${borders[@]+"${borders[@]}"} ${hazards[@]+"${hazards[@]}"} ${earlier_law[@]+"${earlier_law[@]}"} ${surfaces[@]+"${surfaces[@]}"}

step "the page's own reader, run over the folder, against the database (stops here if they differ)"
"$PYTHON" scripts/check_export.py "$WORK/served/$build.sqlite" dist

# How this build was made, for a person without access to the host's log: how many steps came from the store. It is a file of
# its own, since it is about the build and not the law: every other file is the same with a store and without (issue #432).
printf '{"found":%s,"reused":%s,"steps":%s}\n' "$store_found" "$reused" "$steps" > dist/data/store.json
# Whether the data was made in this build or taken from the workflow portal-data, and when its first source was asked.
printf '{"taken":%s,"made_at":"%s"}\n' "$data_taken" "$data_made_at" > dist/data/portal_data.json

# The commit this folder is built from, so that a person who asked for it can be told when a change is live (issue #609).
# Netlify gives it as COMMIT_REF; elsewhere there is no such file.
if [ -n "${COMMIT_REF:-}" ]; then printf '{"commit":"%s"}\n' "$COMMIT_REF" > dist/data/deployed.json; fi

# What "Dette arbeider vi med" says (issue #645): the issues with the label portal, and how far each has come, from GitHub's open
# API. A file of its own like store.json, since it is about the work and not the law. When GitHub does not answer, the list on
# the live site is kept with its date, and with none the page links to the issues. It never stops the build.
step "what is on its way (GitHub's issues)"
"$PYTHON" scripts/on_the_way.py --out dist/data/on_the_way.json --live "$LIVE" || echo "the list of what is on its way was not made" >&2

# The earlier page for six sections (site/index.html) is not copied into dist/. Its data file is built from sources whose
# licence the contract marks as not verified (SSB, Klass, Felles datakatalog), and issue #125 says such data is linked
# and counted, not offered for download, until the publisher has confirmed. The owner decided on 20 Dec 2026 that such
# sources are used and named: the forms from Oppgaveregisteret, the lines from Norsk Lovtidend, SSB's figures and the
# services of Felles datakatalog are in the build, each with its licence flag false. The earlier page is still not copied; its value cases enter the build as steps.

step "done: build $build in dist/"
