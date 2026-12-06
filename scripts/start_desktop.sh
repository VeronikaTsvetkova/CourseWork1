#!/bin/bash
set -e
export DISPLAY=:99
Xvfb :99 -screen 0 1440x1000x24 &
fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 2
x11vnc -display :99 -forever -shared -nopw -rfbport 5900 -listen 127.0.0.1 >/tmp/x11vnc.log 2>&1 &
sleep 1
websockify --web=/usr/share/novnc 6080 127.0.0.1:5900 >/tmp/websockify.log 2>&1 &
python -m coursework
