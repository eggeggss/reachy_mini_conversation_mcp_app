import os

target = os.path.expanduser("~/reachy_mini_conversation_app/src/reachy_mini_conversation_app/tools/traffic.py")
script = os.path.expanduser("~/reachy_mini_conversation_app/src/reachy_mini_conversation_app/tools/write_traffic.py")
open(target, "w", encoding="utf-8").write(open(script).read().split("\n\n", 1)[1])

