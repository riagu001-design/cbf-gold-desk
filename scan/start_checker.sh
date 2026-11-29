#!/bin/bash
# Start the 5m checker detached (survives the session's 2 h background-task limit). No-op if it is already running.
D=/home/user/cbf-gold-desk/scan
# 29 Nov 2026: the Swissquote recorder (sq_feed.py) runs detached too
G=/home/user/gold-desk
if ! { [ -f $G/sq_record.pid ] && kill -0 "$(cat $G/sq_record.pid)" 2>/dev/null && grep -q sq_feed "/proc/$(cat $G/sq_record.pid)/cmdline" 2>/dev/null; }; then
  setsid nohup python3 "$D/sq_feed.py" >> $G/sq_record.log 2>&1 < /dev/null &
  echo "Swissquote recorder started"
fi
if [ "$(bash $D/checker_ok.sh)" = RUNNING ]; then echo "already RUNNING"; exit 0; fi
setsid nohup bash "$D/loop.sh" >/dev/null 2>&1 < /dev/null &
sleep 1; bash "$D/checker_ok.sh"
