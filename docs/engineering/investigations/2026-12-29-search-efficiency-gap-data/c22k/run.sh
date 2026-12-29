#!/bin/bash
# run.sh MODE --option value ... : one chess22k harness process
here="$(cd "$(dirname "$0")" && pwd)"
exec java -Xmx700m -cp "$here/out-lab" LabC22k "$@"
