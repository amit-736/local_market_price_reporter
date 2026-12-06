#!/usr/bin/env bash
# Render build script: install packages, collect static files, create the database with demo data.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Adds demo accounts, products, markets, prices and photos. Skipped if the data already exists.
python manage.py seed_data
