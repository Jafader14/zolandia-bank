#!/bin/bash

# Stop the script if any command fails
set -e

# Use the first argument as the commit message, or default to a timestamp
COMMIT_MSG="${1:-Update: $(date '+%Y-%m-%d %H:%M:%S')}"

# Stage all changes, commit to local Git, and push to GitHub
git add .
git commit -m "$COMMIT_MSG"
git push
