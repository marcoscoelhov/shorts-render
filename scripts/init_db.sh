#!/bin/bash
# Initialize the database

docker-compose exec api python -m app.core.init_db