# Twitter Clone (CSCI143 Final Project)

![build](https://github.com/matthshiel/twitter-final/actions/workflows/build.yml/badge.svg)

A Twitter clone built with Flask and Postgres, running in Docker, on ~3.2M real tweets.

## Features
- Home page: newest tweets, 20 per page
- Create account / login / logout (passwords hashed)
- Post messages
- Full text search with a RUM index, ranked by relevance, matches highlighted
- "Did you mean" spelling suggestions with pg_trgm

## Running it
    git clone https://github.com/matthshiel/twitter-final.git
    cd twitter-final
    docker compose up -d --build        # site on port 1145
    ./load_data.sh                      # load the tweets
    ./test.sh                           # run the tests

## Design notes
- schema: services/postgres/schema.sql (tables users, credentials, tweets, words + indexes)
- app: services/web/project/__init__.py
