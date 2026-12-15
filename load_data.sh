#!/bin/bash

files='/data/tweets/geoTwitter21-01-01.zip'

echo '================================================================================'
echo 'load pg_normalized_batch'
echo '================================================================================'
time echo "$files" | parallel -j 10 ./load_normalized_batch.sh
echo 'post-load: words table, id counters, statistics'
docker compose exec -T db psql -U hello_flask hello_flask_dev <<'EOF'
INSERT INTO words (word)
SELECT word FROM ts_stat('SELECT to_tsvector(''simple'', text) FROM tweets')
WHERE word ~ '^[a-z]+$' AND ndoc >= 5
ON CONFLICT DO NOTHING;
SELECT setval(pg_get_serial_sequence('users','id_users'),  (SELECT max(id_users)  FROM users));
SELECT setval(pg_get_serial_sequence('tweets','id_tweets'), (SELECT max(id_tweets) FROM tweets));
ANALYZE;
EOF
