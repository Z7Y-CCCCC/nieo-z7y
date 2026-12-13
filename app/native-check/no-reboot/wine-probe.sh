#!/bin/bash
# Private WSL/Wine probe. No Windows mounts, desktop sockets, or real network
# are shared with the client. Staging must use the verified exact archive.
set -Eeuo pipefail

if [[ ${1:-} == worker ]]; then
    phase=${3:-backend-only}
    case $phase in backend-only|client|client-help) ;; *) exit 2 ;; esac
    [[ $(id -u) == 65534 && $(id -g) == 65534 ]]
    grep -Eq '^CapEff:[[:space:]]+0000000000000000$' /proc/self/status
    [[ ! -e /init && ! -e /mnt/c && ! -e /mnt/wslg ]]
    [[ -z $(ip -o route show table main) && -z $(ip -o -6 route show table main) ]]
    [[ $(ip -o link show | wc -l) == 1 ]]
    ip -o addr show lo | grep -q '127.0.0.1/8'
    echo "[verified] private loopback only; unprivileged; no workstation mounts."
    asset_test=1
    if [[ ${NIEO_SEALED_ORIGINAL:-} == 1 ]]; then
        # This path is only for the isolated archive lab. The normal backend
        # and ordinary Windows launcher always keep their original settings.
        [[ $(readlink /proc/self/ns/net) == "$NIEO_LAB_NS" ]]
        [[ $(sha256sum /original/NieoData/ip.txt | cut -d' ' -f1) == 986571b2e00f015ad3de66276bba36c47887b802c88363d0e42c9b2b70adbafc ]]
        lab_ip=$(cut -d: -f1 /original/NieoData/ip.txt)
        ip -4 -o address show dev lo scope host | grep -Fq " $lab_ip/32 "
        [[ $(ip -4 route get "$lab_ip" | head -1) == "local $lab_ip dev lo "* ]]
        asset_test=0
        echo "[verified] Archive lab: original ip.txt, host-scope address on private lo."
    fi

    export HOME=/state/home XDG_RUNTIME_DIR=/state/xrun DISPLAY=:97
    export WINEPREFIX=/state/prefix WINEARCH=win64 WINEDEBUG=-all
    export LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=3 RUST_LOG=nieo_ruffle=debug,nieo=info
    if [[ $asset_test == 0 ]]; then
        export RUST_LOG=error,nieo_ruffle=info,ruffle_core=error,avm_trace=off
        for old in /state/input.txt /state/input.processing /state/view.xwd; do
            if [[ -f $old || -L $old ]]; then unlink "$old"; fi
        done
        for log in client backend resources; do
            if [[ -f /state/$log.log && ! -L /state/$log.log ]]; then
                mv -T "/state/$log.log" "/state/$log-$(date +%s).log"
            fi
        done
    fi
    mkdir -p "$HOME"
    wine=/usr/lib/wine/wine64
    xvfb='' resource='' backend='' client='' audio_pid='' audio_stream='' warm=''
    cleanup() {
        local pid
        for pid in "$client" "$warm" "$audio_stream" "$audio_pid" "$resource" "$backend" "$xvfb"; do
            if [[ -n $pid ]]; then kill "$pid" 2>/dev/null || :; fi
        done
        if [[ -n $audio_pid && -p /state/game.pcm && ! -L /state/game.pcm ]]; then unlink /state/game.pcm; fi
        if [[ $phase == client* || ! -f /kit/luvi-linux-x64 ]]; then
            /usr/lib/wine/wineserver -k 2>/dev/null || :
        fi
    }
    trap cleanup EXIT

    if [[ $phase == client-help ]]; then
        [[ -x $wine ]]
        cd /original
        timeout --kill-after=2s 20s "$wine" Nieo.exe --help </dev/null
        exit
    fi

    exec 5<&0 6>&1
    python3 -u - > /state/backend.log 2>&1 <<'PY' &
import os
import subprocess
import sys
from pathlib import Path
linked=os.getenv("NIEO_FRIENDS")=="1" and Path("/kit/luvi-linux-x64").is_file()
if Path("/kit/luvi-linux-x64").is_file():
    argv = ["/kit/luvi-linux-x64", "/kit/luvit-app.zip", "--", "game/friend-entry.lua" if linked else "local.lua"]
else:
    argv = ["/usr/lib/wine/wine64", "/kit/luvit.exe", "local.lua"]
with subprocess.Popen(
    argv,
    cwd="/state/backend", stdin=5 if linked else subprocess.PIPE, stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
) as proc:
    if os.getenv("NIEO_SEALED_ORIGINAL") == "1":
        # Retain game milestones, not account fields or hex dumps.
        for line in proc.stdout:
            if linked and line.startswith(b"Z7Y_EVENT ") and len(line)<=4096:
                os.write(6,line)
                continue
            if any(tag in line for tag in (b"[LOGIN-PARSE]", b"[CMD-105]", b"[LocalGame]", b"[Handler]", b"error:", b"stack traceback", b"[local] Save failed")):
                if not any(tag in line.lower() for tag in (b"email", b"password", b"token", b"keyseed", b"session", b"@")):
                    sys.stdout.buffer.write(line)
    else:
        for data in iter(lambda: proc.stdout.read1(65536), b""):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
    code = proc.wait()
    print(f"Backend exit: {code}", flush=True)
    raise SystemExit(code)
PY
    backend=$!
    exec 5<&- 6>&-
    if [[ $asset_test == 0 ]]; then export Z7Y_WAIT_BACKEND=1; fi
    NIEO_ASSET_ROOT=/original/NieoData NIEO_LOCAL_IP="$asset_test" python3 -u /kit/resource_host.py >/state/resources.log 2>&1 &
    resource=$!
    # Initialize the private display and Wine while the Lua data loads.
    # Permit Wine bootstrap and graphics setup while Lua loads. The resource
    # server holds all game content until the three readiness checks pass.
    if [[ $phase == client ]]; then
        echo "[verified] Display warming."
        [[ -x $wine ]]
        mkdir -p "$XDG_RUNTIME_DIR" /state/original
        mkdir -m 1777 -p /tmp/.X11-unix
        chmod 700 "$XDG_RUNTIME_DIR"
        if [[ $asset_test == 0 && -x /opt/usr/bin/pulseaudio && -x /opt/usr/bin/parec ]]; then
            # Private Pulse server with one synthetic output and its monitor only.
            # No sound card, microphone, system daemon, host socket or TCP module.
            mods=/opt/usr/lib/pulse-16.1+dfsg1/modules
            libs=/opt/usr/lib/x86_64-linux-gnu
            pulse_libs=$mods:$libs:$libs/pulseaudio:/usr/lib/x86_64-linux-gnu/pulseaudio
            mkdir -m 700 /tmp/game-pulse
            export PULSE_SERVER=unix:/tmp/game-pulse/native
            export PULSE_RUNTIME_PATH=/tmp/game-pulse
            if [[ -p /state/game.pcm && ! -L /state/game.pcm ]]; then unlink /state/game.pcm; fi
            LD_LIBRARY_PATH=$pulse_libs /opt/usr/bin/pulseaudio -n --daemonize=no \
              --exit-idle-time=-1 --use-pid-file=no --disallow-exit --disable-shm \
              --realtime=no --high-priority=no --log-level=error --dl-search-path="$mods" \
              -L "module-null-sink sink_name=nieo rate=44100 channels=2 format=s16le" \
              -L "module-native-protocol-unix socket=/tmp/game-pulse/native" >/state/mixer.log 2>&1 &
            audio_pid=$!
            for tick in {1..35}; do
                if [[ -S /tmp/game-pulse/native ]] || ! kill -0 "$audio_pid" 2>/dev/null; then break; fi
                sleep 0.035
            done
            if [[ -S /tmp/game-pulse/native ]] && mkfifo -m 600 /state/game.pcm; then
                LD_LIBRARY_PATH=$pulse_libs /opt/usr/bin/parec --raw --format=s16le --rate=44100 \
                  --channels=2 --latency-msec=50 --device=nieo.monitor >/state/game.pcm 2>>/state/mixer.log &
                audio_stream=$!
                echo "[verified] Private playback mixer ready."
            else
                unset PULSE_SERVER PULSE_RUNTIME_PATH
                echo "[probe] Mixer unavailable, continuing without sound."
            fi
        fi
        # Do not rewrite 72.7 MB on every launch. A missing or different
        # working copy still comes from the checksum-verified original.
        [[ ! -L /state/original/Nieo.exe ]]
        if ! cmp -s /original/Nieo.exe /state/original/Nieo.exe; then
            cp --reflink=auto /original/Nieo.exe /state/original/Nieo.exe
        fi
        if [[ ! -L /state/original/NieoData ]]; then ln -s /original/NieoData /state/original/NieoData; fi
        Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp >/state/display.log 2>&1 &
        xvfb=$!
        for tick in {1..50}; do xdotool getdisplaygeometry >/dev/null 2>&1 && break; sleep 0.03; done
        xdotool getdisplaygeometry
        /usr/lib/wine/wineserver -p25 >/dev/null 2>&1 || :
        graphics=()
        if [[ ${2:-} == gl ]]; then graphics=(--graphics gl); fi
        if [[ $asset_test == 0 ]]; then
            python3 -I -S -B - <<'PY'
import http.client,time
until=time.monotonic()+12
while time.monotonic()<until:
    c=http.client.HTTPConnection("127.0.0.1",37777,timeout=.6)
    try:
        c.request("GET","/_nieo_probe_ready")
        if c.getresponse().read()==b"NIEO_RESOURCE_PROBE_V1":break
    except (OSError,http.client.HTTPException):pass
    finally:c.close()
    time.sleep(.05)
else:raise SystemExit("Local resource listener unavailable")
PY
            (cd /state/original; exec "$wine" Nieo.exe --hostname 127.0.0.1 --port 37777 "${graphics[@]}") </dev/null >/state/client.log 2>&1 &
            client=$!
            echo "[verified] Client bootstrap running; content gated."
        fi
    fi
    if ! python3 - "$backend" "$resource" <<'PY'
import os, socket, sys, time, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
login = ("127.0.0.1", 1863)
if os.getenv("NIEO_SEALED_ORIGINAL") == "1":
    from pathlib import Path
    ip, port = Path("/original/NieoData/ip.txt").read_text().strip().split(":")
    login = (ip, int(port))
for _ in range(188):
    for name, pid in zip(("backend", "resource host"), sys.argv[1:]):
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            raise SystemExit(f"{name} exited before readiness; client not started")
    try:
        for endpoint in (login, ("127.0.0.1", 5000)):
            with socket.create_connection(endpoint, 0.3):
                pass
        with opener.open("http://127.0.0.1:37777/_nieo_probe_ready", timeout=0.5) as f:
            if f.read() == b"NIEO_RESOURCE_PROBE_V1":
                break
    except OSError:
        pass
    time.sleep(0.06)
else:
    raise SystemExit("Offline backend was not ready; client not started.")
PY
    then
        tail -n 25 /state/backend.log /state/resources.log >&2
        exit 1
    fi
    touch /tmp/z7y-game-ready
    echo "[verified] Local login, game and resource listeners are ready."
    if [[ $phase == backend-only ]]; then
        echo "[verified] Backend-only run completed; Nieo.exe was not executed."
        exit 0
    fi

    echo "[probe] Opening unchanged Nieo.exe in private Wine."
    if [[ -z $client ]]; then
        (cd /state/original; exec "$wine" Nieo.exe --hostname 127.0.0.1 --port 37777 "${graphics[@]}") </dev/null >/state/client.log 2>&1 &
        client=$!
    fi
    held=0
    last_pointer=0
    while kill -0 "$client" 2>/dev/null; do
        # The desktop normally sends "up" on focus loss. A disconnected
        # viewer must not leave the virtual left button pressed forever.
        if (( held && SECONDS-last_pointer >= 20 )); then
            xdotool mouseup 1 || :
            held=0
        fi
        if [[ -f /state/input.txt && ! -L /state/input.txt ]]; then
            mv /state/input.txt /state/input.processing
            while read -r action x y; do
                case $action in
                    click|move|down|up) if [[ $x =~ ^[0-9]{1,4}$ && $y =~ ^[0-9]{1,4}$ ]] && (( 10#$x < 1280 && 10#$y < 800 )); then
                        last_pointer=$SECONDS
                        case $action in
                            down)
                                if (( held )); then xdotool mouseup 1 || :; fi
                                held=1
                                xdotool mousemove "$x" "$y" mousedown 1 sleep 0.04 || :
                                ;;
                            up)
                                if (( held )); then
                                    xdotool mousemove "$x" "$y" sleep 0.04 mouseup 1 || xdotool mouseup 1 || :
                                    held=0
                                fi ;;
                            move) xdotool mousemove "$x" "$y" || : ;;
                            click)
                                if (( held )); then xdotool mouseup 1 || :; held=0; fi
                                xdotool mousemove "$x" "$y" click --delay 20 1 || : ;;
                        esac
                    fi ;;
                    key) case $x in Return|Tab|Escape|space|BackSpace|Up|Down|Left|Right|Delete) xdotool key "$x" || : ;; esac ;;
                    text) if [[ $x =~ ^[0-9a-zA-Z_.@-]{1,48}$ ]]; then xdotool type -- "$x" || :; fi ;;
                    stop) kill "$client" || : ;;
                esac
            done < /state/input.processing
            unlink /state/input.processing
        fi
        # Do not write 4 MB blank frames ten times per second while a brand
        # new Wine prefix is being prepared. Control/stop remains responsive.
        if [[ $asset_test == 0 && ! -e /tmp/z7y-asset-started ]]; then
            sleep .07
            continue
        fi
        if xwd -silent -root -out /state/view.tmp 2>/dev/null; then
            mv /state/view.tmp /state/view.xwd
        fi
        if [[ $asset_test == 0 ]]; then sleep 0.09; else sleep 0.6; fi
    done
    wait "$client"
    exit
fi

base=$(realpath "${1:?Private rootfs directory required}")
source=$(realpath "${2:?Verified exact client stage required}")
project=$(realpath "${3:?Trusted backend project required}")
phase=${6:-backend-only}
case $phase in backend-only|client|client-help) ;; *) echo 'Expected backend-only, client or client-help' >&2; exit 2 ;; esac
[[ $base =~ ^/var/tmp/nieo-wine-[A-Za-z0-9]+$ ]]
[[ $(uname -m) == x86_64 && $(id -u) == 0 ]]
[[ $(sha256sum "$source/Nieo.exe" | cut -d' ' -f1) == e984017ba4bbcf6f4150c19d40563ba7393f2cdf6c70e436cab5230a0035f634 ]]
[[ $(sha256sum "$source/NieoData/nieo.manifest" | cut -d' ' -f1) == 21421f9c2b56ba0d15b74df0b76f85ab0b67fa88e07e2bf97e08892c798ed472 ]]

if [[ ${4:-} && $4 != stage ]]; then
    bundle=$(realpath "$4")
    [[ $(dirname "$bundle") == "$base" && $(basename "$bundle") =~ ^game-[A-Za-z0-9]+$ ]]
    [[ -f $bundle/original/Nieo.exe && -f $bundle/kit/resource_host.py ]]
else
    bundle=$(mktemp -d "$base/game-XXXXXX")
    chmod 755 "$bundle"
    mkdir -p "$bundle/original" "$bundle/kit" "$bundle/state/backend"
    echo "WINE_GAME_BUNDLE=$bundle"
    cp "$source/Nieo.exe" "$bundle/original/"
    cp -R "$source/NieoData" "$bundle/original/"
    cp "$project/runtime/luvit.exe" "$project/native-check/resource_host.py" "$bundle/kit/"
    cp "$project/backend/local.lua" "$bundle/state/backend/"
    for component in config core data game handlers servers utils; do
        cp -R "$project/backend/$component" "$bundle/state/backend/"
    done
    chmod -R a+rX "$bundle/original" "$bundle/kit"
    chown -R 65534:65534 "$bundle/state"
    if [[ ${4:-} == stage ]]; then echo "WINE_GAME_STAGED=$bundle"; exit 0; fi
fi
[[ $(sha256sum "$bundle/original/Nieo.exe" | cut -d' ' -f1) == e984017ba4bbcf6f4150c19d40563ba7393f2cdf6c70e436cab5230a0035f634 ]]
[[ $(sha256sum "$bundle/original/NieoData/nieo.manifest" | cut -d' ' -f1) == 21421f9c2b56ba0d15b74df0b76f85ab0b67fa88e07e2bf97e08892c798ed472 ]]
if [[ -f $project/native-check/no-reboot/luvi-linux-x64 && -f $project/native-check/no-reboot/luvit-app.zip ]]; then
    install -m 755 "$project/native-check/no-reboot/luvi-linux-x64" "$bundle/kit/luvi-linux-x64"
    install -m 644 "$project/native-check/no-reboot/luvit-app.zip" "$bundle/kit/luvit-app.zip"
fi
cp "$0" "$bundle/worker.sh"
mkdir -p "$base/root"/{original,kit,state}
touch "$base/root/worker.sh"
chmod 711 "$base"

# The official private rootfs supplies bwrap. Never bind the host root, /init,
# real desktop sockets, or global WSL/Windows directories into the execution.
scope=(
    --unshare-all --unshare-user --disable-userns
    --uid 65534 --gid 65534 --cap-drop ALL --die-with-parent --new-session --clearenv
    --ro-bind "$base/root" / --proc /proc --dev /dev --perms 01777 --tmpfs /tmp --tmpfs /run
    --ro-bind "$bundle/original" /original --ro-bind "$bundle/kit" /kit
    --ro-bind "$bundle/worker.sh" /worker.sh --bind "$bundle/state" /state
    --setenv PATH /usr/bin:/bin:/usr/sbin:/sbin --chdir /state
)
exec setpriv --reuid=65534 --regid=65534 --clear-groups --bounding-set=-all --no-new-privs "$base/root/usr/bin/bwrap" "${scope[@]}" /bin/bash /worker.sh worker "${5:-}" "$phase"
