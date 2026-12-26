"""The queue file after the next run of the bot, for the copy of the app that the screen tests open. usage: next_queue.py <docs> (in a copy of the repo)"""
import json, os, sys
__file__ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "four_test.py")
exec(compile(open(__file__).read().split('{"now": now')[0], __file__, "exec"))
w, hist, _ = begin(); T.run(w, hist, 3); q = json.loads(pq.QUEUE.read_text()); json.dump(q, open(os.path.join(sys.argv[1], "data/queue.json"), "w"), ensure_ascii=False)
b = json.loads(T.appdata.BOT.read_text()); json.dump(b, open(os.path.join(sys.argv[1], "data/bot.json"), "w"), ensure_ascii=False); print(q["goal"], q["times"], len(q["items"]), len(q["auto"]), b["times"])
