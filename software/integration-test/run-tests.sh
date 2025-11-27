#!/bin/bash

set -e

SCRIPT_DIR=$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )
echo "Script dir: $SCRIPT_DIR"

cd $SCRIPT_DIR/

rm -rf venv/
python3 -m venv venv
source ./venv/bin/activate
pip install -r requirements.txt

python3 -m pytest tests/ --junitxml=test_report.xml