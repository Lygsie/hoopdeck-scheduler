"""Follow lines and series numbers. One row per scheduled post.
id: (pill text in the video, caption line, series name or None, number)
"""
IQ, DB = "Court IQ Challenge", "Coaches Debate"
DAILY = "Follow: new video every day"
DRILL = "Follow: new drill every week"
PLAN = {
 "pdec22": (DAILY, "Coach juniors? Follow @hoopdeck.app for a new video every day 🏀", None, 0),
 "pdec22b": (DAILY, "Been there? Follow @hoopdeck.app for more sideline moments and coaching help every day 🏀", None, 0),
 "pdec23": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pdec24": (DAILY, "Follow @hoopdeck.app for junior coaching help every day 🏀", None, 0),
 "pdec25": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pdec26": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pdec27": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pdec28": (DAILY, "Follow @hoopdeck.app for junior coaching help every day 🏀", None, 0),
 "pdec29": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pdec30": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pdec31": (DAILY, "Follow @hoopdeck.app for a new junior coaching video every day in January 🏀", None, 0),
 "pdec21m": (DAILY, "Coached U10s? You belong here. Follow @hoopdeck.app 😂", None, 0),
 "pjan03": (DAILY, "Follow @hoopdeck.app for more A or B stat calls 📊", None, 0),
 "pjan04": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan05": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pjan07": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan08": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pjan10": (DAILY, "Follow @hoopdeck.app for a new junior coaching video every day 🏀", None, 0),
 "pjan11": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan12": (DAILY, "Follow @hoopdeck.app if you coach kids like this one 🏀", None, 0),
 "pjan15": (DAILY, "Follow @hoopdeck.app for a new junior coaching video every day 🏀", None, 0),
 "pjan16": (DAILY, "Follow @hoopdeck.app for more A or B stat calls 📊", None, 0),
 "pjan17": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan18": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan19": (DAILY, "Follow @hoopdeck.app for more sideline moments and coaching help every day 🏀", None, 0),
 "pjan22": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pjan24": (DAILY, "Follow @hoopdeck.app for a new junior coaching video every day 🏀", None, 0),
 "pjan25": (DRILL, "Follow @hoopdeck.app for a new junior drill every week 🏀", None, 0),
 "pjan26": (DAILY, "Follow @hoopdeck.app for easier game days and a new coaching video every day 🏀", None, 0),
 "pjan29": (DAILY, "Follow @hoopdeck.app for a new junior coaching video every day 🏀", None, 0),
 "pjan31": (DAILY, "New season, new drills. Follow @hoopdeck.app 🏀", None, 0),
}
# Numbered series. Court IQ #1-3 already went out (20-22 Dec: open player, 3 passes, out of position).
for n, i in enumerate(["pjan06", "pjan13", "pjan20", "pjan23", "pjan27", "pjan30"], 4):
    PLAN[i] = (f"Follow for challenge #{n+1}", f"Follow @hoopdeck.app so you don't miss #{n+1} 🧠", IQ, n)
for n, i in enumerate(["pdec23b", "pjan02", "pjan09", "pjan14", "pjan21", "pjan28"], 1):
    PLAN[i] = (f"Follow for debate #{n+1}", f"Follow @hoopdeck.app for debate #{n+1} 🔥", DB, n)


def caption(pid, cap):
    pill, line, series, n = PLAN[pid]
    if line in cap: return cap
    ps = cap.split("\n\n")
    k = next(i for i, p in enumerate(ps) if "👉 hoopdeck.app" in p)
    if "hoopdeck.app/shop" in ps[k]: k = len(ps) - 1  # freebie posts: keep "Grab it" next to the offer
    ps.insert(k, line)
    out = "\n\n".join(ps)
    return f"{series} #{n} 🏀\n{out}" if series else out


def stamp(spec, pid):
    """Put the follow line and series number into a video spec."""
    text, _, series, n = PLAN[pid]
    spec["follow"] = text
    if series:
        spec["series"] = f"{series} #{n}"
        if spec.get("cover"): spec["cover"]["kicker"] = f"{series} #{n}"
    return spec
