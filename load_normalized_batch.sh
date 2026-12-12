#!/bin/sh
python3 -u load_tweets_batch.py --db=postgresql://hello_flask:hello_flask@localhost:55555/hello_flask_dev --inputs "$1"
