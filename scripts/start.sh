#!/bin/bash
# Start all services for Shorts Generator

set -e

# Ensure directories exist
mkdir -p artifacts logs

# Copy environment file if it doesn't exist
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example. Please edit it with your API keys."
    exit 1
fi

# Start Docker Compose services
docker-compose up -d

echo ""
echo "Services started!"
echo "- API/Hub: http://localhost:8080"
echo "- PostgreSQL: localhost:5432"
echo ""
echo "To check logs:"
echo "  docker-compose logs -f api"
echo "  docker-compose logs -f worker"
echo ""
echo "To stop:"
echo "  docker-compose down"