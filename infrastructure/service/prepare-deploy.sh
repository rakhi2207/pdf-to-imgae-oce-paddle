#!/bin/bash

set -e

if [ ! -d "venv" ]; then
  python3 -m venv venv
fi

source venv/bin/activate
CODEARTIFACT_AUTH_TOKEN=`aws codeartifact get-authorization-token --domain clarivate-cpa-devops-dev --domain-owner 113386572393 --region us-east-1 --query authorizationToken --output text`
pip config --site set global.index-url https://aws:$CODEARTIFACT_AUTH_TOKEN@clarivate-cpa-devops-dev-113386572393.d.codeartifact.us-east-1.amazonaws.com/pypi/ipidp/simple/

pip install -r requirements.txt
pip list | grep ipidp

cdktf get

