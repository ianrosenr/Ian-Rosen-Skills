"""The test container of shipit home: the page and the app of one branch, with made-up data, next to the real app.

    python3 tests/try_home.py start [branch or folder]   put this code in the test container, and print its address. Nothing typed: the folder of this file
    python3 tests/try_home.py stop [--force]             shut it down, and remove its container, image and data

There is one test container. It belongs to the folder where you type the command: a start from there replaces it, and a start from another folder waits.
It ends by itself after 60 minutes. Guide: docs/home.md, "Test a change of the app".
The app of the branch runs in a sandbox of macOS. It cannot read your home folder, change other files or use the network.
Outside the sandbox, only this file and home/container/compose.yaml of its folder count. From the branch, Docker gets only the files of the image.
"""

import fcntl
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path.home().resolve() / ".claude" / "shipit" / "home-test"  # the code, the made-up data and the log. It goes away at the end
LOCK = DATA.with_suffix(".lock")  # who has the test container. A program that ends, also by a crash, frees it
NAME, PAGE, MINUTES = "shipit-dash-test", 4757, 60
# localhost, not 127.0.0.1: a browser then never sends the login cookie of the real app to the code of a branch.
SETTINGS = {"IRS_HOME_PAGE": f"http://localhost:{PAGE}", "IRS_HOME_PORT": "4759"}  # the app of the branch. compose.yaml has the same values
APP = Path("tests") / "try_home_app.py"


def run(*args, **more):
    return subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL, capture_output=True, text=True, **more)


def caller():
    """Who asks: the repo folder where the command was typed. Each agent has its own."""
    return run("git", "rev-parse", "--show-toplevel").stdout.strip() or os.getcwd()


def taken(file):
    """Take the lock. True when another process has it."""
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True


def record(file):
    file.seek(0)
    try:
        return json.loads(file.read())
    except ValueError:  # it starts at this moment
        return {}


def write(file, **facts):
    file.seek(0)
    file.truncate()
    file.write(json.dumps(facts))
    file.flush()


def end(pid):
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def build_dir():
    """What Docker reads. It is not in DATA, so the app of the branch cannot write it."""
    return DATA.with_name(DATA.name + "-build")


def remove():
    """Remove all of the test container, also what a crash left."""
    if shutil.which("docker"):
        run("docker", "compose", "-p", NAME, "down", "--remove-orphans")
        if images := run("docker", "images", "-q", NAME).stdout.split():
            run("docker", "rmi", "-f", *set(images))
    shutil.rmtree(DATA, ignore_errors=True)
    shutil.rmtree(build_dir(), ignore_errors=True)


def get_code(what):
    """Copy the code of a branch on GitHub, or of a folder with its changes that are not committed."""
    code = DATA / "code"
    if what.startswith(("/", ".", "~")):
        folder = Path(what).expanduser().resolve()
        if not (folder / "home").is_dir():
            sys.exit(f"{folder} is not a folder of this repo")
        shutil.copytree(folder, code, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".env*"))
    else:
        r = run("git", "clone", "-q", "--depth", "1", "--branch", what, "--", run("git", "-C", ROOT, "remote", "get-url", "origin").stdout.strip(), code)
        if r.returncode:
            sys.exit(f"GitHub gave no branch {what}: {r.stderr.strip()[-300:]}")
    if not (code / APP).exists():
        sys.exit(f"{what} is older than the test container. Merge main into it first")


def start(what):
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    file, me, told = LOCK.open("a+"), caller(), None
    while taken(file):
        now = record(file)
        if now.get("who") == me:
            end(now["pid"])
        elif now and now != told:
            print(f"The test container is in use: {now['what']}, from {now['who']}. This command waits until it is free.", flush=True)
            told = now
        time.sleep(1)
    write(file, who=me, what=what, pid=os.getpid())
    remove()
    DATA.mkdir(mode=0o700)
    log = tempfile.TemporaryFile("w+")
    try:
        get_code(what)
        p = subprocess.Popen([sys.executable, __file__, "hold", str(file.fileno())], pass_fds=[file.fileno()], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, cwd="/", env=docker_env())
    except BaseException:
        remove()
        raise
    write(file, who=me, what=what, pid=p.pid)
    while p.poll() is None and not (DATA / "ready").exists():
        time.sleep(0.2)
    if p.poll() is not None:
        log.seek(0)
        sys.exit(f"The test container did not start.\n{log.read()[-3000:]}")
    if not (address := link()):
        end(p.pid)
        p.wait()
        sys.exit("The test container did not start. The app of the branch gave no correct link")
    print(f"The test container runs {what}.\nOpen this link, it works one time: {address}\n"
          f"Another browser: open {SETTINGS['IRS_HOME_PAGE']} and press \"Let this browser in\".\n"
          f"Shut it down after the test: python3 {Path(__file__).resolve()} stop\nIt ends by itself after {MINUTES} minutes.")


def link():
    """The link to the test page from DATA/ready, or None when it holds something else."""
    try:
        fd = os.open(DATA / "ready", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        text = os.read(fd, 200).decode("ascii", "replace") if stat.S_ISREG(os.fstat(fd).st_mode) else ""
    finally:
        os.close(fd)
    return text if re.fullmatch(re.escape(SETTINGS["IRS_HOME_PAGE"]) + r"/enter\?code=[A-Za-z0-9_-]{1,100}", text) else None


def sandbox():
    """The rules of macOS for the app of the branch. The last rule that fits counts."""
    paths = lambda *all_: " ".join(f"(subpath {json.dumps(str(Path(p).resolve()))})" for p in all_)  # noqa: E731
    return f"""(version 1) (allow default)
(deny file-read-data {paths(Path.home())}) (allow file-read-data {paths(DATA, sys.prefix, sys.base_prefix)})
(deny file-write*) (allow file-write* {paths(DATA)} (subpath "/dev"))
(deny network-outbound) (deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc"))
(deny process-exec (literal "/bin/launchctl") (literal "/usr/bin/osascript") (literal "/usr/bin/open"))"""


def app_env():
    """Nothing of the owner: no token, no login, no folder and no program of their own."""
    return {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(DATA / "world" / "me"), "TMPDIR": str(DATA / "tmp"), "LANG": "en_US.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", **SETTINGS}


def docker_env():
    """For the process outside the sandbox: what docker needs, and no token of the owner."""
    keep = ("PATH", "HOME", "TMPDIR", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_CERT_PATH", "DOCKER_TLS_VERIFY")
    return {**{k: os.environ[k] for k in keep if k in os.environ}, "PYTHONDONTWRITEBYTECODE": "1", **SETTINGS}


def build_input():
    """compose.yaml of this folder, and the files of the image of the branch. Call it before the app of the branch starts."""
    branch, build = DATA / "code" / "home", build_dir()
    for part in ("web", "container"):
        files = [branch.parent, branch, branch / part, *(branch / part).rglob("*")]
        if any(f.is_symlink() for f in files):  # it can name a file of the owner
            sys.exit(f"The branch has a link in home/{part}. The image takes only real files")
        shutil.copytree(branch / part, build / part, ignore=shutil.ignore_patterns(".*"))  # .env can change what compose does
    shutil.copy(ROOT / "home" / "container" / "compose.yaml", build / "container" / "compose.yaml")
    return build


def start_page(build):
    """Build the image from the files in build, and start its container."""
    if not shutil.which("docker"):
        sys.exit("The container: Docker is not installed")
    try:
        r = run("docker", "compose", "-f", build / "container" / "compose.yaml", "up", "-d", "--wait", "--build", env=docker_env(), timeout=120)
        if r.returncode:
            sys.exit(f"The container: {(r.stderr.strip().splitlines() or ['docker compose failed'])[-1]}")
        with urllib.request.urlopen(f"{SETTINGS['IRS_HOME_PAGE']}/healthz", timeout=5):
            pass
    except (OSError, subprocess.TimeoutExpired) as e:
        sys.exit(f"The container: {e}")


def hold(lock):
    """Runs in the background. It has the lock, the app and the container until a stop signal, and then removes all of it."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    app = None
    try:
        (DATA / "tmp").mkdir()
        build = build_input()
        app = subprocess.Popen(["sandbox-exec", "-p", sandbox(), sys.executable, str(DATA / "code" / APP), str(DATA)], env=app_env(), cwd=DATA, stdin=subprocess.DEVNULL)
        start_page(build)
        until = time.monotonic() + 30
        while not (DATA / "link").exists():
            if app.poll() is not None or time.monotonic() > until:
                sys.exit("The app of the branch did not start")
            time.sleep(0.1)
        (DATA / "link").rename(DATA / "ready")
        app.wait(MINUTES * 60)
    except subprocess.TimeoutExpired:
        pass
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if app:
            app.kill()
            app.wait()
        remove()
        with os.fdopen(lock, "r+") as file:
            file.truncate(0)


def stop(force):
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    file = LOCK.open("a+")
    if taken(file):
        now = record(file)
        if now.get("who") != caller() and not force:
            sys.exit(f"The test container is in use: {now.get('what')}, from {now.get('who')}. To stop it anyway: add --force")
        end(now["pid"])
        until = time.monotonic() + 60
        while taken(file):
            if time.monotonic() > until:
                sys.exit(f"Process {now['pid']} did not end")
            time.sleep(0.2)
    remove()  # also when it does not run: a crash can leave parts
    file.truncate(0)
    print("The test container is off. Its container, image and data are removed.")


def main():
    words = sys.argv[1:]
    if words[:1] == ["start"] and len(words) < 3:
        start(words[1] if words[1:] else str(ROOT))
    elif words in (["stop"], ["stop", "--force"]):
        stop(len(words) == 2)
    elif words[:1] == ["hold"]:
        hold(int(words[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
