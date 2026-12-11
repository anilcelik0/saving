"""
Host side of integration_test/phase11_flow_test.dart: builds and installs the test APK (device 127.0.0.1:8000 -> PC :80,
the live server), takes the screenshots, plays the second player through the API and runs the host commands of the test.

Usage: python tool/device_flow2.py OUT_DIR [BUDDY_JSON] [--only step,step] [--target integration_test/x.dart]
BUDDY_JSON = {"username", "password"} of a test guest (created through POST auth/guest/); never committed. Only the
flows that play a second player need it (phase11_flow_test.dart).
Server-side help (Plus, jeton of the two test players) goes through `manage.py shell`; only those two users are touched.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
HOME = Path.home()
ADB = str(HOME / "Android/sdk/platform-tools/adb.exe")
FLUTTER = str(HOME / "flutter/3.50.1/bin/flutter.bat")
PKG = "tr.com.appmanager.lineup"
API = "http://localhost/api/v1/"

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("buddy", nargs="?")
ap.add_argument("--only", default="")
ap.add_argument("--target", default="integration_test/phase11_flow_test.dart")
ap.add_argument("--timeout", type=int, default=2400)
args = ap.parse_args()
OUT = Path(args.out)
OUT.mkdir(parents=True, exist_ok=True)
for f in list(OUT.glob("*.png")) + list(OUT.glob("*.log")):
    f.unlink()
BUDDY = json.loads(Path(args.buddy).read_text()) if args.buddy else {"username": "", "password": ""}


def adb(*a, **kw):
    return subprocess.run([ADB, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw).stdout


def server(code: str) -> str:
    """Python in the web container; only the two test players are ever touched."""
    r = subprocess.run(["docker", "compose", "exec", "-T", "web", "python", "manage.py", "shell", "-v", "0"],
                       input=code, capture_output=True, text=True, encoding="utf-8", cwd=REPO)
    if r.returncode:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "server error")
    return r.stdout.strip()


HEAD = """
from datetime import timedelta
from django.utils import timezone
from accounts.models import User
from billing import services as b
from billing.models import Entitlement
from lineup_games.models import *
def u(n): return User.objects.get(app__slug="lineup", username=n)
def coins(n, to):
    x = u(n); d = to - b.coin_balance(x)
    if d: b.credit(x, d, "test", note="device test")
def plus(n, on):
    b.set_entitlement(u(n), "plus", timezone.now() + (timedelta(days=1) if on else timedelta(minutes=-1)), "admin")
"""
token = None


def api(method, path, data=None, auth=True):
    global token
    if auth and token is None:
        token = api("POST", "auth/login/", {"app": "lineup", "identifier": BUDDY["username"],
                                            "password": BUDDY["password"]}, auth=False)["access"]
    req = urllib.request.Request(API + path, method=method, data=None if data is None else json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if auth else {})})
    try:
        with urllib.request.urlopen(req) as r:
            body = r.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:200]}") from None


def play_streak(run, guesses):
    for g in guesses:
        if run["status"] != "playing":
            break
        data = api("POST", f"lineup/games/runs/{run['id']}/moves/", {"guess": g})
        run = data.get("run", data)
    return end(run)


def end(run):
    run = api("GET", f"lineup/games/runs/{run['id']}/")
    while run["status"] == "playing":  # play on until a mistake
        move = {"slot": 0} if run.get("mode") == "timeline" or "line" in run else {"guess": "higher"}
        api("POST", f"lineup/games/runs/{run['id']}/moves/", move)
        run = api("GET", f"lineup/games/runs/{run['id']}/")
    if run.get("can_continue"):
        run = api("POST", f"lineup/games/runs/{run['id']}/give-up/")
    return run


DECK = {"name": "Dost destesi", "attribute_name": "Yıl", "value_type": "date", "unit": "", "lower_label": "daha önce",
        "higher_label": "daha sonra",
        "cards": [{"id": None, "title": f"Dost {y}", "subtitle": "", "value": str(y)} for y in range(1900, 1960, 10)]}


def buddy_decks():
    return api("GET", "lineup/games/decks/")


def command(cmd, *a):
    if cmd == "prepare":
        return server(HEAD + f"""
for n in ({a[0]!r}, {BUDDY['username']!r}):
    coins(n, 100); plus(n, True)
CustomDeck.objects.filter(owner__username__in=({a[0]!r}, {BUDDY['username']!r}), owner__app__slug="lineup").delete()
UserBlock.objects.filter(user__username__in=({a[0]!r}, {BUDDY['username']!r})).delete()
DeckUnlock.objects.filter(user__username__in=({a[0]!r}, {BUDDY['username']!r})).delete()
print("ok")""")
    if cmd == "prepare_release":  # release_flow_test.dart: decks of two play categories, jeton, Plus
        return server(HEAD + f"""
from lineup_games import catalog
x = u({a[0]!r}); coins({a[0]!r}, 200); plus({a[0]!r}, True)
CustomDeck.objects.filter(owner=x).delete()
from lineup_games.models import JokerStock; JokerStock.objects.filter(user=x).delete()
cat = catalog.load(); pcs = {{}}
for d in cat.decks:
    pcs.setdefault(cat.play_category(d).slug, []).append(d)
chosen = [s for s, ds in sorted(pcs.items()) if len(ds) >= 2][:2]
for s in chosen:
    for d in pcs[s]:
        DeckUnlock.objects.get_or_create(user=x, deck=d)
print(",".join(chosen))""").splitlines()[-1]
    if cmd == "offline_runs":
        return " ".join(server(HEAD + f"""
x = u({a[0]!r})
r = Run.objects.filter(user=x).exclude(offline_id=None).order_by("-created_at")
last = r.first()
print(f"{{r.count()}} runs; last " + (f"{{last.mode}} {{last.status}} score={{last.score}} jokers={{last.jokers_used}} "
      f"swaps={{last.swaps_used}} continues={{last.continues_used}} moves={{last.moves.count()}}" if last else "none")
      + f"; coins={{b.coin_balance(x)}}")
from lineup_games.services import joker_stock; j = joker_stock(x.pk); print(f"stock={{j['joker']}}/{{j['swap']}}")""").splitlines()[-2:])
    if cmd == "launcher":
        adb("shell", "am", "start", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME")
        time.sleep(3)
        shot(a[0] if a else "launcher")
        launch()
        time.sleep(3)
        return "ok"
    if cmd == "coins":
        return server(HEAD + f"coins({a[0]!r}, {int(a[1])}); print('ok')")
    if cmd == "plus":
        return server(HEAD + f"plus({a[0]!r}, {a[1] == 'on'}); print('ok')")
    if cmd == "buddy_accept_invite":
        inv = api("GET", "lineup/games/deck-invites/")["incoming"]
        api("POST", f"lineup/games/deck-invites/{inv[0]['id']}/", {"accept": True})
        shared = buddy_decks()["shared"]
        run = api("POST", "lineup/games/runs/", {"mode": "streak", "custom_deck": shared[0]["id"]})
        try:
            api("PUT", f"lineup/games/decks/{shared[0]['id']}/", DECK)
            return "ERR buddy could edit a shared deck"
        except RuntimeError as e:
            edit = str(e)[:40]
        try:
            api("POST", f"lineup/games/decks/{shared[0]['id']}/invites/", {"username": a[0] if a else "x"})
            return "ERR buddy could share a shared deck"
        except RuntimeError:
            pass
        return f"accepted, run {end(run)['status']}, edit refused ({edit})"
    if cmd == "buddy_lost_deck":
        shared = buddy_decks()["shared"]
        return "ok" if not shared else "ERR deck still shared after revoke"
    if cmd == "buddy_invites":
        deck = api("POST", "lineup/games/decks/", DECK)
        api("POST", f"lineup/games/decks/{deck['id']}/invites/", {"username": a[0]})
        return "invited"
    if cmd == "buddy_invite_refused":
        deck = buddy_decks()["own"][0]
        try:
            api("POST", f"lineup/games/decks/{deck['id']}/invites/", {"username": a[0]})
            return "ERR a blocked player could invite"
        except RuntimeError as e:
            return f"refused: {e}"
    if cmd == "buddy_plays":
        run = api("POST", f"lineup/social/challenges/{a[0]}/accept/")["run"]
        return f"buddy score {end(run)['score']}"
    if cmd == "buddy_challenges":
        run = api("POST", "lineup/games/runs/", {"mode": "streak", "deck": "demo-galatasaray-1",
                                                 "attribute": "club_goals"})
        run = end(run)
        c = api("POST", "lineup/social/challenges/", {"run": run["id"]})
        api("POST", f"lineup/social/challenges/{c['code']}/send/", {"username": a[0]})
        return c["code"]
    if cmd == "notification":
        time.sleep(4)
        dump = adb("shell", "dumpsys", "notification", "--noredact")
        found = []
        for block in dump.split("NotificationRecord(")[1:]:
            if f"pkg={PKG}" in block[:400]:
                m = re.search(r"android\.title=\w+ \((.*?)\)\n", block)
                n = re.search(r"android\.text=\w+ \((.*?)\)\n", block)
                found.append(f"{m and m.group(1)} / {n and n.group(1)}")
        return " ; ".join(found) or "none"
    if cmd == "offline":
        adb("reverse", "--remove", "tcp:8000")
        return "ok"
    if cmd == "online":
        adb("reverse", "tcp:8000", "tcp:80")
        return "ok"
    if cmd == "background":
        adb("shell", "am", "start", "-a", "android.settings.SETTINGS")
        time.sleep(int(a[0]))
        shot("bg_settings")
        launch()
        time.sleep(3)
        return "ok"
    if cmd == "deeplink":
        return adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d",
                   f"https://appmanager.com.tr/lineup/c/{a[0]}", PKG).strip().replace("\n", " ")[:200] or "ok"
    return f"ERR unknown command {cmd}"


def launch():
    adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")


def shot(name):
    with open(OUT / f"{name}.png", "wb") as f:
        subprocess.run([ADB, "exec-out", "screencap", "-p"], stdout=f)


def run_host(n, line):
    try:
        answer = command(*line.split())
    except Exception as e:  # noqa: BLE001 - the test gets the reason
        answer = f"ERR {e}"
    write(f"HOSTED {n} {line} -> {answer}")
    safe = re.sub(r"[\"'`$\\\n]", " ", answer)[:300]
    adb("shell", f"run-as {PKG} sh -c 'echo \"{safe}\" > files/host_{n}.tmp && mv files/host_{n}.tmp files/host_{n}'")


lock = threading.Lock()


def write(line):
    with lock:
        print(line, flush=True)
        with open(OUT / "flow.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


VALUES = server("""
import json
from lineup_cards.models import CardValue
o = {}
for v in CardValue.objects.filter(card__deck__isnull=False).select_related("card", "attribute"):
    o.setdefault(v.card.title, {})[v.attribute.name] = (float(v.number) if v.number is not None
        else v.year * 10000 + (v.month or 0) * 100 + (v.day or 0))
print(json.dumps(o))
""").splitlines()[-1]
defines = OUT / "defines.json"
defines.write_text(json.dumps({"API_URL": "http://127.0.0.1:8000/api/v1", "BUDDY": BUDDY["username"],
                               "ONLY": args.only}), encoding="utf-8")
env = {**os.environ, "ANDROID_HOME": str(HOME / "Android/sdk"), "FLUTTER_SUPPRESS_ANALYTICS": "true"}
build = subprocess.run([FLUTTER, "build", "apk", "--debug", "-t", args.target, f"--dart-define-from-file={defines}"],
                       cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
(OUT / "build.txt").write_text(build.stdout + build.stderr, encoding="utf-8")
if "Built " not in build.stdout:
    sys.exit("build failed\n" + (build.stdout + build.stderr)[-3000:])
adb("push", str(ROOT / "build/app/outputs/flutter-apk/app-debug.apk"), "/data/local/tmp/lineup-flow.apk")
for _ in range(6):  # MIUI sometimes refuses the first try (INSTALL_FAILED_USER_RESTRICTED)
    r = subprocess.run([ADB, "shell", "pm install -r /data/local/tmp/lineup-flow.apk"], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip(), flush=True)
    if "Success" in r.stdout:
        break
    time.sleep(5)
else:
    sys.exit("not installed")
adb("shell", "rm", "-f", "/data/local/tmp/lineup-flow.apk")
adb("reverse", "tcp:8000", "tcp:80")
adb("shell", f"run-as {PKG} sh -c 'rm -f files/host_*'")
(OUT / "values.json").write_text(VALUES, encoding="utf-8")
adb("push", str(OUT / "values.json"), "/data/local/tmp/lineup-values.json")
adb("shell", f"run-as {PKG} cp /data/local/tmp/lineup-values.json files/values.json")
adb("shell", "rm", "-f", "/data/local/tmp/lineup-values.json")
adb("logcat", "-c")
launch()

started = time.time()
hosted = set()
proc = subprocess.Popen([ADB, "logcat", "-v", "raw", "-s", "flutter"], stdout=subprocess.PIPE, text=True,
                        encoding="utf-8", errors="replace")
threading.Timer(args.timeout, proc.kill).start()
for raw in proc.stdout:
    line = raw.rstrip()
    if "LUTEST " not in line:
        if "EXCEPTION CAUGHT" in line or "Exception" in line[:80]:
            write("RAW " + line[:300])
        continue
    line = line[line.index("LUTEST "):]
    write(line)
    if line.startswith("LUTEST SHOT "):
        threading.Thread(target=shot, args=(line[12:].strip(),)).start()
    elif line.startswith("LUTEST HOST "):
        _, _, n, cmd = line.split(" ", 3)
        if n in hosted:
            continue
        hosted.add(n)
        threading.Thread(target=run_host, args=(n, cmd)).start()
    elif line.startswith("LUTEST DONE"):
        break
proc.kill()
write(f"took {time.time() - started:.0f} s, screens: {OUT}")
os._exit(0)
