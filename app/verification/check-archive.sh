#!/bin/bash
# Execute only the local Lua application in a read-only copy of its modules.
set -euo pipefail
root=/var/tmp/nieo-wine-dlCu5i
app=$(realpath "$(dirname "$0")/../backend")
[[ $(id -u) == 0 && -f $app/archive-selftest.lua && -f $root/game-dsplLm/kit/luvit-app.zip ]]
mounts=()
main=archive-selftest.lua
if [[ ${1:-} == --content ]]; then
    main=content-fixture.lua
    mounts+=(--ro-bind "$app/../gm/content.json" /state/content.json --ro-bind "$app/../verification/content-fixture.lua" /state/content-fixture.lua)
elif [[ ${1:-} == --matrix ]]; then
    main=archive-matrix.lua
    mounts+=(--ro-bind "$app/../gm/assets.json" /state/catalogue.json --ro-bind "$app/archive-matrix.lua" /state/archive-matrix.lua)
elif [[ ${1:-} == --friend && ${2:-} =~ ^[12]$ ]]; then
    main=room-fixture.lua
    mounts+=(--setenv NIEO_FRIENDS 1 --setenv Z7Y_SIDE "$2" --ro-bind "$app/../verification/room-fixture.lua" /state/room-fixture.lua)
elif (( $# != 0 )); then exit 2; fi
for part in config core data game handlers utils; do mounts+=(--ro-bind "$app/$part" "/state/$part"); done
exec setpriv --reuid=65534 --regid=65534 --clear-groups --bounding-set=-all --no-new-privs \
    "$root/root/usr/bin/bwrap" --unshare-all --unshare-user --disable-userns --uid 65534 --gid 65534 \
    --cap-drop ALL --die-with-parent --new-session --clearenv --ro-bind "$root/root" / \
    --proc /proc --dev /dev --perms 01777 --tmpfs /tmp --tmpfs /run --tmpfs /state \
    --ro-bind "$root/game-dsplLm/kit" /kit "${mounts[@]}" \
    --ro-bind "$app/archive-selftest.lua" /state/archive-selftest.lua \
    --ro-bind "$app/archive-audit.lua" /state/archive-audit.lua \
    --setenv PATH /usr/bin:/bin --setenv NIEO_SEALED_ORIGINAL 1 --chdir /state \
    /kit/luvi-linux-x64 /kit/luvit-app.zip -- "$main"
