#!/bin/bash

files='/data/tweets/geoTwitter21-01-01.zip'

echo '================================================================================'
echo 'load pg_normalized_batch'
echo '================================================================================'
time echo "$files" | parallel -j 10 ./load_normalized_batch.sh
