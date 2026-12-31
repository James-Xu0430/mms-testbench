#!/bin/bash
MMS_ROOT=$(cd "$(dirname "$0")" && pwd) || exit 1
cd "$MMS_ROOT" || exit 1
if [ -r /share/EDA/soft2/empyrean/setup.bash ]; then
  source /share/EDA/soft2/empyrean/setup.bash
fi
cd "$MMS_ROOT" || exit 1
mkdir -p dut runs || exit 1
export PYTHONIOENCODING=utf-8
exec python3 -B menu.py
