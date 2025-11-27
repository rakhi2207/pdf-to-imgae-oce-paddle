#!/bin/bash

set -e

cd $(dirname "$0")

mkdir -p ../build/traffic-tester
rm -f ../build/traffic-tester/traffic-tester.zip
zip ../build/traffic-tester/traffic-tester.zip traffic_tester.py

echo Zip file created for traffic tester lambda
