#!/bin/sh
set -eu
exec xvfb-run -a -s "-screen 0 1600x1000x24 -nolisten tcp" sh -ec '
    openbox >/tmp/openbox.log 2>&1 &
    manager=$!
    trap "kill $manager 2>/dev/null || true" EXIT
    timeout 10 sh -c "until xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 0x; do sleep 0.1; done"
    python -c "import platform, tkinter; print(platform.platform(), platform.python_version(), tkinter.TkVersion)"
    tint2 >/tmp/tint2.log 2>&1 &
    SAVID_X11_TEST=1 python -m unittest discover -v -s /workspace/dev/tests
'
