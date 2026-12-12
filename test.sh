#! /bin/bash
set -ex

URL=http://localhost:1145
C="curl -fsS --max-time 3"      # -f: fail on HTTP errors; --max-time: page must be fast
JAR=$(mktemp)                    # cookie jar for staying logged in
U="testuser$RANDOM"             # fresh username every run

# lint: catches typos / obviously broken python
flake8 --select=E9,F services/web

# ---------- / (home) ----------
$C $URL/ > /dev/null
$C $URL/ | grep -qi 'login'                 # logged out: login link visible
# TODO: page 2 loads; shows at most 20 messages; next-page link exists
$C "$URL/?page=2" > /dev/null

# ---------- /create_account ----------
$C -c $JAR -d "username=$U&password=pw1&confirm_password=pw1&age=20" $URL/create_account > /dev/null
# duplicate account -> error message shown
$C -d "username=$U&password=pw1&confirm_password=pw1&age=20" $URL/create_account | grep -qi 'exist'
# TODO: mismatched passwords -> error message
#
$C -d "username=${U}_2&password=pw1&confirm_password=pw2&age=20" $URL/create_account | grep -qi 'do not match'

# ---------- /login ----------
# TODO: wrong password -> error message
$C -d "username=$U&password=wrongpw" $URL/login | grep -qi 'password incorrect'
# TODO: correct password with -c $JAR -> then $URL/ with -b $JAR shows 'logout'
$C -c $JAR -d "username=$U&password=pw1" $URL/login > /dev/null
$C -b $JAR $URL/ | grep -qi 'logout'

# ---------- /create_message ----------
# TODO: post text="hello $U" while logged in (-b $JAR), then grep for it on $URL/
$C -b $JAR --data-urlencode "text=hello from $U" $URL/create_message > /dev/null
$C -b $JAR $URL/ | grep -qi "hello from $U"

# ---------- /logout ----------
# TODO: after logout, home shows 'login' again
$C -b $JAR -c $JAR $URL/logout > /dev/null
if $C -b $JAR $URL/ | grep -qi 'logout'; then
    echo "FAIL: still logged in after logout"; exit 1
fi

$C -b $JAR $URL/ | grep -qi 'login'

# ---------- /search ----------
# TODO: ?query=hello returns results; matched words highlighted (<mark> or <b>);
#       a query with a ' in it doesn't crash (SQL injection); next page link works
#
$C "$URL/search?query=$U" | grep -qi '<mark>'

$C "$URL/search?query=$U" | grep -qi "$U"
$C "$URL/search?query=hello&page=2" > /dev/null
# a very common word must still be fast (forces FTS + index + LIMIT)
$C --max-time 1 "$URL/search?query=coronavirus" > /dev/null
$C --max-time 1 "$URL/search?query=coronavirus&page=2" | grep -qi '<mark>'

# TODO (task 7): misspelled query shows a suggestion

$C "$URL/search?query=o%27brien" > /dev/null
$C -d "username=o%27brien&password=x" $URL/login > /dev/null
$C "$URL/search?query=query=coronavirsu" | grep -qi 'did you mean'
echo ALL TESTS PASSED
