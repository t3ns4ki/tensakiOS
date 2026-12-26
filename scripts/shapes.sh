#!/bin/bash
set -eu
mkdir -p .build
g++ -std=c++20 -O0 -Ithemes/m3shapes/include scripts/shapes.cpp themes/m3shapes/src/{core,morph,shapes}/*.cpp $(pkg-config --cflags --libs Qt6Core Qt6Gui) -o .build/shapes
.build/shapes > themes/shapes.json
scripts/loader-geometry
