#!/bin/sh
set -eu
HOME=$(mktemp -d)
export HOME
export WINEPREFIX="$HOME/prefix"
exec xvfb-run -a -s "-screen 0 1600x1000x24 -nolisten tcp" sh -ec '
    openbox >/tmp/openbox.log 2>&1 &
    /usr/lib/wine/wine64 /opt/python/python.exe -c "import sys, tkinter; print(sys.platform, sys.version, tkinter.TkVersion)"
    export WINEDLLOVERRIDES="mscoree,mshtml,winedbg=;ucrtbase=n,b"
    timeout 240 /usr/lib/wine/wine64 /opt/python/python.exe -m unittest discover -v -s tests
'
