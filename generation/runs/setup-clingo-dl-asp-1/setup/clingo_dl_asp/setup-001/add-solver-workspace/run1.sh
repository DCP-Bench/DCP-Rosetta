#!/bin/sh
# usage: run1.sh dir
docker run --rm --network none --read-only --tmpfs /tmp -v "$(realpath $1)":/input:ro dcp-eval/clingo_dl_asp:v1
