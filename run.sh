#!/bin/bash
MMS_ROOT=$(cd "$(dirname "$0")" && pwd) || exit 1
cd "$MMS_ROOT" || exit 1
source /share/EDA/soft2/empyrean/setup.bash || exit 1
command -v alps || exit 1
alps -ver
python3 -B selftest.py || exit 1
if [ "$#" -eq 0 ]; then set -- smoke all; fi
exec python3 -B mms.py "$@"
