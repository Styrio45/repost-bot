#!/bin/bash
# The tests of the bot, each in its own copy of the project: no network, the real data is never touched.
#   bash tests/run.sh           the bot: posting times, Buffer, waiting list, scenes of the novels, mix of the kinds, statistics, comments, followers, phone queue, Snapchat (about a minute)
#   bash tests/run.sh videos    the factory of Snapchat videos (needs: npm ci --prefix quiz, and Playwright's Chromium)
#   bash tests/run.sh quiz      the quiz questions and their pictures (same needs)
#   bash tests/run.sh instagram the reader of the Instagram file, with two false ones (needs ffmpeg)
#   bash tests/run.sh screens   the app on a phone and on a computer (needs Playwright's Chromium; PNG files in the folder shown at the end)
#   ONLY="comments|mix" bash tests/run.sh    only the parts with these names
# Python: pip install -r requirements.txt scipy zstandard   (another Python: PYTHON=/path/to/python bash tests/run.sh)
cd "$(dirname "$0")/.." || exit 1
T=$PWD/tests; PY=${PYTHON:-python3}; W=$(mktemp -d); R=$W/results; mkdir "$R"
FIRST=89053d9d8d74a63e22b052e6e27cba1ee1282edd       # 22/12/2026: 21 clips wait, the day automatic publishing starts
FOUR=ad9569e6a40ca614c9841c6049573dfecd99f7ea        # 26/12/2026: the queue and Buffer the night before four posts a day
MIX=90858d812257943ed83f2ac23aa265b8992f3d8f         # 31/12/2026: 13 scenes, 11 stories and 6 told memes among the clips that wait, the list sorted by ear
for c in $FIRST $FOUR $MIX; do git cat-file -e "$c^{commit}" 2> /dev/null || git fetch -q --depth 1 origin "$c" || exit 1; done
export IG_USER_ID=1 IG_ACCESS_TOKEN=EAGx OUT=$W/pictures; mkdir "$OUT"
offline() { HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 http_proxy=http://127.0.0.1:9 "$@"; }
copy() {                                                                        # without what the real Buffer said: its numbers, its comments
  local d; d=$(mktemp -d -p "$W" copy.XXXX); git ls-files -z -c -o --exclude-standard -- . ':!data/comments.json' ':!docs/data/comments.json' ':!docs/data/words.json' ':!data/left_out.json' ':!docs/data/left_out.json' | xargs -0 cp --parents -t "$d"; echo "$d"
}
since() {                                                                       # a copy with the data of that day
  local d; d=$(copy); git archive "$1" "${@:2}" | tar -x -C "$d"; rm -f "$d"/{data,docs/data}/{comments,left_out}.json "$d/docs/data/words.json"; echo "$d"
}
drawing() {                                                                     # a copy that can draw the quizzes
  [ -d "${MODULES:=$PWD/quiz/node_modules}" ] || { echo "first: npm ci --prefix quiz   (or MODULES=/folder/node_modules)" >&2; return 1; }
  local d; d=$(copy); ln -s "$MODULES" "$d/quiz/node_modules"; echo "$d"
}
go() {                                                                          # one part, in the background; in the tests of the bot, no more at a time than processors
  local name=$1 dir=$2; shift 2; [[ $name =~ ${ONLY:-.} ]] || return 0
  while [ "$(jobs -rp | wc -l)" -ge "${ATONCE:-99}" ]; do wait -n; done
  (cd "$dir" && s=$SECONDS && { offline timeout 110 "$@" > "$R/$name" 2>&1; e=$?; echo "$((SECONDS - s)) s" >> "$R/$name"; echo "exit $e" >> "$R/$name"; }) &
}

case ${1:-bot} in
  bot)
    ATONCE=$(nproc)
    D=$(since $FIRST data docs/data); echo '{"clips": []}' > "$D/data/aside.json"; go "publishing" "$D" "$PY" "$T/auto_test.py" cases
    D=$(since $FIRST data docs/data); echo '{"clips": []}' > "$D/data/aside.json"; go "five days" "$D" "$PY" "$T/auto_test.py" days 5
    D=$(since $FIRST data docs/data); echo '{"clips": []}' > "$D/data/aside.json"; go "phone" "$D" "$PY" "$T/phone_test.py"
    for part in "picks hits given" "trouble places" "alarm christmas"; do
      D=$(since $FOUR data/aside.json); cp "$D/data/aside.json" "$D/data/real_aside.json"
      git archive $FIRST data/history.json docs/data/queue.json docs/data/app.json | tar -x -C "$D"; go "waiting list: $part" "$D" "$PY" "$T/aside_test.py" $part
    done
    for part in now late refused long; do D=$(since $FOUR data docs/data); go "four a day: $part" "$D" "$PY" "$T/four_test.py" $part; done
    for part in "kinds shortage" fortnight by_hand; do D=$(since $FOUR data docs/data); cp data/footage.npz "$D/data/"; go "voice-overs: $part" "$D" "$PY" "$T/voice_test.py" $part; done
    for part in "words ears pace" memory first weeks liked fallen; do D=$(since $MIX data docs/data); go "mix: $part" "$D" "$PY" "$T/mix_test.py" $part; done
    for part in "box reserve heard ask" example life; do D=$(since $MIX data docs/data); go "youtube: $part" "$D" "$PY" "$T/youtube_test.py" $part; done
    for part in words asks copies people reposters pictures counts trouble; do D=$(since $FIRST data docs/data); echo '{"clips": []}' > "$D/data/aside.json"; go "comments: $part" "$D" "$PY" "$T/comments_test.py" $part; done
    D=$(copy); go "growth" "$D" "$PY" "$T/growth_test.py"
    D=$(copy); go "statistics" "$D" "$PY" "$T/trends_test.py"
    D=$(copy); SNAPTMP=$D go "snapchat" "$D" "$PY" "$T/snap_test.py" ;;
  videos)
    export PW=playwright
    for part in make real "days 130"; do D=$(drawing) || exit 1; go "$part" "$D" "$PY" "$T/stock_test.py" $part; done ;;
  quiz)
    D=$(drawing) || exit 1; Q=$T/quiz
    go "questions" "$D" "$PY" "$Q/questions.py"; go "mix" "$D" "$PY" "$Q/mix.py" 365
    go "a year of foot" "$D" "$PY" "$Q/years.py" foot 1095; go "a year of anime" "$D" "$PY" "$Q/years.py" anime 1095; wait
    for x in "foot odd,under,count,gone" "anime odd,under,count,gone"; do (cd "$D" && "$PY" "$Q/samples.py" "$OUT/${x%% *}.json" $x 2 > /dev/null); done; (cd "$D" && "$PY" "$Q/samples.py" "$OUT/foot-under.json" foot under 1 > /dev/null)
    go "eyes" "$D" bash -c "'$PY' '$Q/eyes.py' && node '$Q/places.mjs' '$OUT'"; for x in foot anime; do go "pictures of $x" "$D" node "$Q/look.mjs" "$OUT/$x.json" "$OUT"; done ;;
  instagram)
    D=$(since $FOUR data docs/data docs/stats.json); (cd "$D" && "$PY" "$T/instagram/fake.py" . fake) || exit 1
    READ=scripts/read_instagram_export.py
    go "read json" "$D" "$PY" -I $READ . out-json fake/json-part1.zip fake/json-part2.zip; go "read html" "$D" "$PY" -I $READ . out-html fake/html.zip; wait
    go "right posts" "$D" "$PY" "$T/instagram/check.py" . ;;
  screens)
    D=$(since $FOUR data docs/data); (cd "$D" && offline "$PY" "$T/screens/next_queue.py" docs) || exit 1
    python3 -m http.server 8123 --bind 127.0.0.1 --directory "$D/docs" > /dev/null 2>&1 & WEB=$!; sleep 1; export DOCS=$D/docs
    js() { local name=$1 s=$SECONDS; shift; timeout 110 node "$T/screens/$1" "${@:2}" > "$R/$name" 2>&1; echo "exit $?" >> "$R/$name"; sed -i "\$i $((SECONDS - s)) s" "$R/$name"; }
    (js "two spaces: phones" snapchat.js '^(phone|small)$'; js "3D and tabs" tabs.js; js "3D at rest" calm.js) & A=$!              # three at a time: more would be too slow
    (js "two spaces: app, computer" snapchat.js '^(app|computer)$'; js "3D and touch" touch.js; js "growth" growth.js; js "what works" mix.js; js "youtube first" tube.js) & B=$!
    (js "challenge" challenge.js; js "modes: app" modes.js '^app31'; js "modes: others" modes.js '^(web|app20|app30)'
     js "comments" comments.js; js "waiting list tile" tile.js; js "player: foot" reels.js foot; js "player: anime" reels.js anime; js "slow network" slow.js) & C=$!
    go "offline copy" "$PWD" "$PY" "$T/offline_test.py"
    wait $A $B $C; kill $WEB ;;
esac
wait
bad=0
for f in "$R"/*; do
  n=$(grep -cE '^ *FAIL' "$f"); end=$(tail -1 "$f"); [ "$n" = 0 ] && [ "$end" = "exit 0" ] || bad=$((bad + 1))
  said=$(grep -oE '^[0-9]+ passed, [0-9]+ failed' "$f" | tail -1); echo "${f##*/}: ${said:-$(grep -cE '^ *(PASS|ok) ' "$f") passed, $n failed}, $end"; grep -E '^ *FAIL|^Traceback|^[A-Za-z]+Error:' "$f" | cut -c1-300
done
echo; [ $bad = 0 ] && echo "ALL GOOD" || echo "$bad to look at"; echo "details: $W"; [ $bad = 0 ]
