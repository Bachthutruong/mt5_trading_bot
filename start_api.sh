#!/bin/bash
cd /opt/mt5bot
export PYTHONUNBUFFERED=1
pkill -f api_server.py || true
/usr/bin/python3 api_server.py > api_stdout.log 2>&1 &
echo $! > api_server.pid
echo "API Server started in background with PID $(cat api_server.pid)"
