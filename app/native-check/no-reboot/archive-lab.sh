#!/bin/bash
# Offline integration test for the exact Nov 29 archive. Only a new,
# disposable network namespace may contain this build's local endpoint.
set -Eeuo pipefail
base=/var/tmp/nieo-wine-dlCu5i
bundle=$base/game-dsplLm
dir=$(dirname "$(realpath "$0")")
project=$(realpath "$dir/../..")
archive=$bundle/original
server_digest=f057fad63451d88a1c0effc81e3cbb42f72a327737de8bd3bcb3362cf6b10c9e
server=$project/backend
if [[ $server_digest != source ]]; then
    [[ $server_digest =~ ^[0-9a-f]{64}$ ]]
    server=$base/server-$server_digest
fi
[[ $(id -u) == 0 && $(uname -m) == x86_64 ]]
[[ -d $base/root && -f $project/backend/local.lua ]]
if [[ ${1:-} != inside ]]; then
    case ${1:-} in client|backend-only) ;; *) exit 2 ;; esac
    if [[ $server_digest != source ]]; then
        python3 -I -S -B "$dir/server-bundle.py" "$project/backend/startup.z7y" "$base" "$server_digest"
    fi
    if [[ -n ${2:-} ]]; then
        [[ $2 =~ ^lab-[a-zA-Z0-9]{6}$ ]]
        run=$base/$2
        [[ -d $run && ! -L $run && -f $run/.archive-lab && -d $run/state && ! -L $run/state ]]
    else
        run=$(mktemp -d "$base/lab-XXXXXX")
        chmod 711 "$run"
        # game and handlers are mounted read-only below, also on the first
        # run. Copying them from a Windows cloud folder just to hide them
        # under those mounts adds many slow per-file operations.
        mkdir -p "$run/state/backend/"{game,handlers}
        for i in config core data servers utils; do
            cp -R "$server/$i" "$run/state/backend/"
        done
        # Only configure a separate copy of our server, never the original game.
        python3 - "$project/backend/local.lua" "$run/state/backend/local.lua" <<'PY'
import pathlib, sys
source=pathlib.Path(sys.argv[1]).read_text()
for a,b in [
    ("return listen(self, port, '127.0.0.1', callback)",
     "local addr = '127.0.0.1'\n        if port == 9999 then addr = assert(os.getenv('NIEO_ARCHIVE_HOST')) end\n        return listen(self, port, addr, callback)"),
    ('login_port = 1863,', 'login_port = 9999,'),
    ("login_server_address = '127.0.0.1:1863',", "login_server_address = assert(os.getenv('NIEO_ARCHIVE_HOST')) .. ':9999',")
]:
    assert source.count(a)==1
    source=source.replace(a,b)
pathlib.Path(sys.argv[2]).write_text(source)
PY
        chown -R 65534:65534 "$run/state"
        touch "$run/.archive-lab"
    fi
    echo "ARCHIVE_LAB=$(basename "$run")"
    exec 9>"$run/lock"
    flock -n 9
    exec unshare --net --fork --kill-child /bin/bash "$0" inside "$(readlink /proc/self/ns/net)" "$1" "$run"
fi
[[ $4 =~ ^/var/tmp/nieo-wine-dlCu5i/lab-[a-zA-Z0-9]{6}$ && -f $4/.archive-lab ]]
# Verify the three originals exactly once, at the point of use.
[[ $(sha256sum "$archive/Nieo.exe" | cut -d' ' -f1) == e984017ba4bbcf6f4150c19d40563ba7393f2cdf6c70e436cab5230a0035f634 ]]
[[ $(sha256sum "$archive/NieoData/nieo.manifest" | cut -d' ' -f1) == 21421f9c2b56ba0d15b74df0b76f85ab0b67fa88e07e2bf97e08892c798ed472 ]]
[[ $(sha256sum "$archive/NieoData/ip.txt" | cut -d' ' -f1) == 986571b2e00f015ad3de66276bba36c47887b802c88363d0e42c9b2b70adbafc ]]
ns=$(readlink /proc/self/ns/net)
[[ $ns != "$2" && $ns != "$(readlink /proc/1/ns/net)" ]]
[[ $(ip -o link show | wc -l) == 1 && -e /sys/class/net/lo ]]
[[ -z $(ip route show table main) && -z $(ip -6 route show table main) ]]
ip link set lo up
host=$(cut -d: -f1 "$archive/NieoData/ip.txt")
ip address add "$host/32" dev lo scope host
[[ $(ip -4 route get "$host" | head -1) == "local $host dev lo "* ]]
[[ -z $(ip route show table main) && -z $(ip -6 route show table main) ]]
echo "[verified] New network namespace differs from host, lo only, no default or external routes."
audio=()
friend=()
# The original client always remains in its offline network. Communication
# with an invited player consists solely of typed events on inherited pipes.
if [[ $3 == client && -p /dev/stdin ]]; then friend=(--setenv NIEO_FRIENDS 1); fi
# Optional, read-only software mixer; never forward WSLg or a host audio socket.
if [[ -x $base/private-audio/opt/usr/bin/pulseaudio && -x $base/private-audio/opt/usr/bin/parec ]]; then
    audio=(--ro-bind "$base/private-audio/opt" /opt)
fi
modules=()
for name in game handlers; do
    modules+=(--ro-bind "$server/$name" "/state/backend/$name")
done
if [[ $server_digest != source ]]; then
    # Updated modules apply to old 1.0 profiles without replacing their data.
    for name in config core data servers utils; do
        modules+=(--ro-bind "$server/$name" "/state/backend/$name")
    done
fi
# Keep this empty private network; bwrap isolates all other namespaces.
scope=(
    --unshare-all --share-net --unshare-user --disable-userns
    --uid 65534 --gid 65534 --cap-drop ALL --new-session --die-with-parent --clearenv
    --ro-bind "$base/root" / --proc /proc --dev /dev --perms 01777 --tmpfs /tmp --tmpfs /run
    --ro-bind "$archive" /original --ro-bind "$bundle/kit" /kit
    --ro-bind "$project/native-check/resource_host.py" /kit/resource_host.py
    --ro-bind "$dir/wine-probe.sh" /worker.sh --bind "$4/state" /state
    "${modules[@]}"
    "${audio[@]}"
    "${friend[@]}"
    --setenv NIEO_SEALED_ORIGINAL 1 --setenv NIEO_LAB_NS "$ns" --setenv NIEO_ARCHIVE_HOST "$host"
    --setenv PATH /usr/bin:/bin:/usr/sbin:/sbin --chdir /state
)
exec setpriv --reuid=65534 --regid=65534 --clear-groups --bounding-set=-all --no-new-privs "$base/root/usr/bin/bwrap" "${scope[@]}" /bin/bash /worker.sh worker gl "$3"
