#!/bin/bash

set -e

cd $(dirname "$0")/../

mkdir -p build/veracode
rm -f build/veracode/service.zip
zip build/veracode/service.zip service/* -x "service/tests/*" @

echo Zip file created for Veracode scanning
