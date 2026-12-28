# $S/layout.sh: read it, with . "$S/layout.sh", in every shell that works on a clone
[ -z "${ZSH_VERSION-}" ] || emulate sh  # zsh (macOS's own shell) reads this file, and the commands of these recipes, as sh does
unalias -a; unset -f cd chpwd; unset chpwd_functions  # with an alias g=git, a function g of these recipes would be defined as
# git; and a cd of your own that prints would be read as a path
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR  # these
# would send the clones' git commands to the checkout. Fill the next four in once, as they are, not as commands: a new
# shell that worked them out again could get another head, or none.
S= CHECKOUT=; S="/path/to/scratch" CHECKOUT="/path/to/checkout"  # absolute paths, quoted; S a short one: a socket under
# TMPDIR has about 100 characters; and not in your home: tools read the settings of every directory above a clone. Where
# the pinning recipe made one, it is that one. Made with `mktemp -d /var/tmp/bt.XXXXXX`, it is closed to the machine's
# other accounts, which a copied .env must be: a step that runs as one of them (su postgres) fails there for the probe's reason
HEAD_SHA=FULL_COMMIT_ID B=break-test/YYYY-MM-DD  # the head under test (the pinned one, else the checkout's); the fix branch
# (in the pinned-branch setup, the current branch)
case $S,$CHECKOUT in /?*,/?*) [ -d "$CHECKOUT" ] ;; *) false ;; esac ||  # an unquoted space leaves both empty
  { echo "NO LAYOUT: S and CHECKOUT must be absolute paths, and CHECKOUT there: nothing was done" >&2; return 1 2> /dev/null || exit 1; }
(umask 077; mkdir -p "$S/guard") && S=$(CDPATH= cd "$S" && pwd -P) && [ -O "$S" ] && [ -O "$S/guard" ] ||  # by its real path, as tools
  # name what is in it; and yours: another account could change the scripts there that you run
  { echo "NO LAYOUT: the scratch directory cannot be made, or is another account's" >&2; return 1 2> /dev/null || exit 1; }
cor=$(CDPATH= cd "$CHECKOUT" && pwd -P); case $S/ in "$cor"/*) echo "NO LAYOUT: S is in the checkout" >&2; return 1 2> /dev/null || exit 1 ;; esac
[ -e "$S/started" ] || {  # said once, before anything is in it
  [ -z "$(find "$S" -prune \( -perm -001 -o -perm -010 \))" ] || echo "OPEN: other accounts can go into $S (its group's, or any): chmod 700 it before a .env, or a login, is copied there" >&2
  up=$S; while [ -n "$up" ]; do up=${up%/*}; for vp in node_modules package.json .npmrc .yarnrc .yarnrc.yml .pnp.cjs .cargo go.work \
    pyproject.toml pytest.ini tox.ini setup.cfg .eslintrc .eslintrc.json Directory.Build.props; do [ ! -e "$up/$vp" ] ||
      echo "ABOVE THE CLONES: $up/$vp: their tools read it, whoever's it is: take another scratch directory (none is outside /: for one there, say in the report that a pass can rest on it)" >&2; done; done; }
own() {  # own PATH: is it the run's, under $S, with its links and .. followed where it is a directory that is there
  case $1 in /*) ow=$(CDPATH= cd "$1" 2> /dev/null && pwd -P) || ow=$1 ;; *) return 1 ;; esac
  case $ow/ in */../*) return 1 ;; "$S"/*) ;; *) return 1 ;; esac
}
inco() {  # inco PATH: does it lead into the checkout, by whatever name (a link, another spelling)
  case $1 in /*) ;; *) return 1 ;; esac
  ic=$(CDPATH= cd "$1" 2> /dev/null && pwd -P) || ic=$(CDPATH= cd "${1%/*}/" 2> /dev/null && pwd -P) || ic=$1
  while case $ic in //*) ;; *) false ;; esac; do ic=${ic#/}; done  # bash keeps // at the start
  case $ic/ in "$cor"/* | "$CHECKOUT"/*) ;; *) return 1 ;; esac
}
for ve in "${VIRTUAL_ENV-}" "${CONDA_PREFIX-}"; do [ -z "$ve" ] || own "$ve" || {  # an environment of yours, active here: a
  # clone's install would go into it, and a clone's tests would pass on what it has. It is left out of this shell
  PATH=$(printf '%s\n' "$PATH" | tr : '\n' | grep -vxF "$ve/bin" | paste -sd : -); echo "LEFT OUT of this shell: $ve" >&2
  if [ "$ve" = "${VIRTUAL_ENV-}" ]; then unset VIRTUAL_ENV; else unset CONDA_PREFIX CONDA_SHLVL CONDA_DEFAULT_ENV CONDA_PROMPT_MODIFIER; fi; }; done
export PIP_REQUIRE_VIRTUALENV=1  # so that pip, with no environment, stops, and does not install into the machine's Python
for ve in BASH_ENV UV_PROJECT_ENVIRONMENT UV_SYSTEM_PYTHON UV_PYTHON CARGO_TARGET_DIR CARGO_BUILD_TARGET_DIR CARGO_BUILD_BUILD_DIR; do
  # BASH_ENV: each bash that a run starts reads that file first, and it can put an environment of yours back. The others give
  # one place to all your checkouts: a clone's install or build would go into yours, and Cargo would take one clone's
  # build for another's, or for your own. UV_PYTHON stays where it is a version or a name, not a path
  eval "vp=\${$ve-}"; case $ve,$vp in *,) continue ;; UV_PYTHON,*/*) ;; UV_PYTHON,*) continue ;; esac
  own "$vp" || { unset "$ve"; echo "UNSET in this shell: $ve=$vp" >&2; }; done
for ve in PYTHONPATH NODE_PATH CLASSPATH RUBYLIB PERL5LIB; do  # what leads into the checkout: a clone would run its code
  eval "vg=\${$ve-}"; vq=$vg:; while [ -n "$vq" ]; do vp=${vq%%:*}; vq=${vq#*:}
    ! inco "$vp" || { unset "$ve"; echo "UNSET in this shell: $ve=$vg" >&2; break; }; done; done
vq=$PATH:; PATH=; vg=; while [ -n "$vq" ]; do vp=${vq%%:*}; vq=${vq#*:}
  if own "$vp"; then [ "$vp" = "$S/guard" ] || PATH=$PATH:$vp; continue; fi
  case $vp in /*) ve=y; inco "$vp" || [ -e "$vp/../pyvenv.cfg" ] || ve= ;; *) ve= ;; esac  # the tools of the checkout and
  [ -z "$ve" ] || { echo "LEFT OUT of PATH: $vp" >&2; continue; }  # of each Python environment go: they run what is there
  [ -n "$vg" ] || { vg="pip pip3"; PATH=$PATH:$S/guard; }  # before all that stays of yours
  for ve in "$vp"/pip[0-9]*; do [ ! -e "$ve" ] || vg="$vg ${ve##*/}"; done; PATH=$PATH:$vp; done; PATH=${PATH#:}
for vp in $vg; do [ -x "$S/guard/$vp" ] || {  # a pip that is not the clone's own can be a link into an environment of yours
  printf '%s\n' '#!/bin/sh' 'echo "NO PIP HERE: the clone has no environment, or one without pip, or its bin is not first on PATH. The next pip would write elsewhere: nothing was run" >&2; exit 3' > "$S/guard/$vp" && chmod +x "$S/guard/$vp" && { "$S/guard/$vp" 2> /dev/null; [ "$?" = 3 ]; }; } ||
  { echo "NO LAYOUT: no file in $S can be executed (a noexec mount?): take another place for it" >&2; return 1 2> /dev/null || exit 1; }; done
find "$S/guard" -prune -cnewer "$S/guard" -samefile "$S" > /dev/null 2>&1 || {  # what shows what a run changed
  echo "NO LAYOUT: this find has no -cnewer or no -samefile, as BusyBox's has not. With the user's yes, install GNU's (Alpine: findutils; and for the box, util-linux)" >&2; return 1 2> /dev/null || exit 1; }
yours() {  # asks python and python3 whose they are here: a shim or a link can still lead to an environment of yours
  for yo_p in python python3; do
    yo_d=$("$yo_p" -Ic 'import sys; print("" if sys.prefix == sys.base_prefix else sys.prefix)' 2> /dev/null) || continue
    [ -z "$yo_d" ] || own "$yo_d" || { echo "YOURS: $yo_p, in $PWD, is that of your environment $yo_d" >&2; return 1; }; done
}
yours || { echo "NO LAYOUT: a clone's pip would write into it. Take away what leads there (a wrapper on PATH; for pyenv, export PYENV_VERSION=system, or a version), and read this again" >&2; return 1 2> /dev/null || exit 1; }
FIX= FROM=$CHECKOUT  # what clones are made from: "$S/clone", the host's clone, instead where the checkout lacks that head,
# or some of its files (a partial clone)
export CI="${CI:-true}"  # as CI has it: without it vitest, for one, writes a missing snapshot and passes
cn=$(printf %s "$S" | cksum); export COMPOSE_PROJECT_NAME="bt${cn%% *}"  # the run's own: with the name that the project's file
# gives, a clone's `docker compose` would replace the containers that you have running
export TURBO_API=http://127.0.0.1:1 TURBO_TOKEN=none TURBO_CACHE=local:rw  # Turborepo stores what a probe built in the cache that
# the user's team shares, with --force too. The third keeps it from there from version 2.3 on, whatever server and token a script
# names; before that nothing answers at the first, and the second is refused, but a script that gives a server and a token of its own
# still writes there: ask before it runs. A step that stops on "Cannot set `cache` config and other
# cache options" (it has --no-cache or --remote-only): put env -u TURBO_CACHE before that step alone, and only for --no-cache
boxed() {  # boxed RUN, or boxed with a script on its input, for bash (for sh, where there is no bash), which has this file
  # read first. RUN can write in $S, /tmp, /var/tmp, /dev and /run, as root also the kernel's settings (/proc/sys, /sys),
  # and nowhere else: not in the checkout, not on your disks under /run/media, not in your tools, whatever they are set to. It has your home, but what it writes
  # there goes to $S/home-layer. When RUN ends, all that it started is ended. Status 125 and NO BOX: it could not be made,
  # and RUN was not run; with BOX BUSY: another one of this run is open
  export BT_S="$S"
  [ "$#" -gt 0 ] || { bx_f=$(mktemp "$S/tmp/box.XXXXXX") && { echo '. "$BT_S/layout.sh" || exit'; cat; } > "$bx_f" && set -- "$(command -v bash || echo sh)" "$bx_f" || return 125; }
  [ -z "${BT_BOX-}" ] || { "$@"; return; }  # in it already
  bx_r=; [ "$(id -u)" = 0 ] && unshare -mpf --mount-proc --kill-child true 2> /dev/null || bx_r=-r
  command -v flock > /dev/null && unshare $bx_r -mpf --mount-proc --kill-child true 2> /dev/null ||
    { echo "NO BOX: this system gives no mount and process namespaces, or has no unshare and flock that can make them" >&2; return 125; }
  mkdir -p "$S/home-layer/up" "$S/home-layer/work" || { echo "NO BOX: $S cannot be written" >&2; return 125; }
  bx_k=; ! setpriv --pdeathsig KILL true 2> /dev/null || bx_k="setpriv --pdeathsig KILL"  # as root it ends with its caller
  ( flock -n 9 || { echo "BOX BUSY: process $(cat "$S/home-layer/pid") has one open: nothing was run. Wait for it, or endbox" >&2; exit 125; }
    sh -c 'echo "$PPID"' > "$S/home-layer/pid"
    BT_C=$CHECKOUT BX_I="$bx_r $(id -u) $(id -g)" BT_BOX=1 exec $bx_k unshare $bx_r -mpf --mount-proc --kill-child sh -c 'exec 9>&-  # the lock stays with unshare
    bx_no() { echo "NO BOX: $1" >&2; exit 125; }
    bx_w=$PWD; cd "$BT_S" && bx_c=$(CDPATH= cd "$BT_C" && pwd -P) || bx_no "the checkout is not there"
    bx_q=none bx_h=$(CDPATH= cd "${HOME:-/}" && pwd -P) || bx_h=/; case $bx_h/ in // | "$BT_S"/*) bx_h=none ;; *)
      bx_o="lowerdir=$bx_h,upperdir=$BT_S/home-layer/up,workdir=$BT_S/home-layer/work"
      ( cd "$bx_h" && ! grep -qF " $bx_h/" /proc/self/mountinfo &&  # a disk of yours mounted in it would not be seen through the layer
          { mount -t overlay -o "$bx_o,userxattr" overlay "$bx_h" || mount -t overlay -o "$bx_o" overlay "$bx_h"; } 2> /dev/null || exit 1
        find . -maxdepth 3 -type s 2> /dev/null | while IFS= read -r bx_d; do  # from here, under the layer: a service of yours that
          mount -c --bind "$bx_d" "$bx_h/$bx_d"; done; true ) ||  # listens in the home is reached at its own socket, not at a copy
        { bx_q=$bx_h bx_h=none; mount --rbind "$bx_q" "$bx_q" || bx_no "your home cannot be mounted"
          echo "YOUR HOME IS READ-ONLY in the box (a disk is mounted in it, or no layer can be put over it): a run that writes there needs newhome" >&2; } ;; esac
    for bx_d in /tmp /var/tmp /dev/shm /run; do [ ! -d "$bx_d" ] || mount --rbind "$bx_d" "$bx_d" || bx_no "$bx_d cannot be mounted"; done
    case $BT_S/ in "$bx_h"/* | "$bx_q"/*) bx_d=y ;; /tmp/* | /var/tmp/* | /dev/shm/*) bx_d= ;; *) bx_d=y ;; esac  # one mount with /tmp: a rename works
    [ -z "$bx_d" ] || mount -c --rbind . "$BT_S" || bx_no "the scratch directory cannot be mounted"  # from here, not through the layer
    case $bx_c/ in "$BT_S"/*) bx_c=none ;; *) mount --bind "$bx_c" "$bx_c" || bx_no "the checkout cannot be mounted" ;; esac
    bx_m=$(cat /proc/self/mountinfo) && printf "%s\n" "$bx_m" | { while read -r bx_n _ _ _ bx_p bx_o bx_t; do bx_p=$(printf "%b" "$bx_p")
      case " $bx_t" in *" - autofs "*) continue ;; esac; [ ! -p "$bx_p" ] || continue  # to look at one mounts a share, or waits
      [ -e "$bx_p" ] || continue  # hidden by a later mount, here and on the next line: it cannot be reached
      bx_v=$(sed -n "s/^mnt_id:[[:space:]]*//p" /proc/self/fdinfo/0 < "$bx_p") 2> /dev/null && [ "$bx_v" != "$bx_n" ] && continue
      case $bx_p/ in "$BT_S"/*) continue ;; "$bx_c"/ | "$bx_q"/* | /run/media/* | /run/host/* | /run/user/*/gvfs/* | /run/user/*/doc/*) ;;
        "$bx_h"/* | /tmp/* | /var/tmp/* | /dev/* | /proc/* | /sys/* | /run/*) continue ;; esac  # above: your disks and the host, under /run
      mount -o "remount,bind,$bx_o,ro" "$bx_p" 2> /dev/null || bx_no "$bx_p stays writable"; done; } || exit 125
    [ ! -w / ] || bx_no "/ stays writable"; for bx_d in "$bx_c" "$bx_q"; do [ "$bx_d" = none ] || [ ! -w "$bx_d" ] || bx_no "$bx_d stays writable"; done
    bx_h=${HOME:-/}; for bx_d in "$bx_h/.gradle" "${GRADLE_USER_HOME:-/none}" "$bx_h/.kotlin" "$bx_h/.local/share/kotlin" "${XDG_DATA_HOME:-/none}/kotlin" "$bx_h/.m2/mvnd"; do
      case $bx_d in */mvnd) bx_d=$bx_d/registry ;; *) bx_d=$bx_d/daemon ;; esac  # a build daemon of yours that runs would build outside
      [ ! -d "$bx_d" ] || mount -t tmpfs none "$bx_d" || bx_no "$bx_d cannot be hidden"; done
    unset SCCACHE_SERVER_UDS; export SCCACHE_SERVER_PORT=42260  # so would the compile server of your sccache
    cd "$bx_w" || bx_no "$bx_w is not there"
    bx_i=${BX_I#-r }; case $BX_I in -r*) set -- unshare -U --map-user="${bx_i% *}" --map-group="${bx_i#* }" -- "$@"
      unshare -U --map-user="${bx_i% *}" --map-group="${bx_i#* }" true 2> /dev/null || bx_no "this unshare gives no second user namespace" ;; esac
    unset BX_I BT_C bx_w bx_c bx_h bx_q bx_o bx_d bx_m bx_i bx_t
    "$@"; exit "$?"' boxed "$@" ) 9> "$S/home-layer/lock"  # the shell stays, as the first process, which takes in what the others
}  # leave: as the last command, RUN would be that process itself where sh is bash
endbox() {  # ends the box that is open, and all that is in it, once its process is seen to hold the lock: a number alone can
  # have come to name another process of yours
  eb_p=$(cat "$S/home-layer/pid" 2> /dev/null) && [ -n "$eb_p" ] && for eb_f in "/proc/$eb_p/fd"/*; do
    [ ! "$eb_f" -ef "$S/home-layer/lock" ] || { kill -KILL "$eb_p"; return; }; done
  echo "NOTHING ENDED: the process that has the box open is not known, or it has ended" >&2; return 1
}
inbox() { [ -n "${BT_BOX-}" ] || { echo "NOT IN THE BOX: nothing was run. Start this with boxed" >&2; return 1; }; }
newtmp() { nt_d=$(mktemp -d "${S:?}/tmp/XXXXXX") && TMPDIR=$nt_d && export TMPDIR; }
newhome() {  # (newhome && RUN), in ( ): an empty home, for a JVM too, which asks the account for its home, not HOME.
  # XDG_RUNTIME_DIR stays: it leads to services of yours (a rootless Docker), which a run can need. _JAVA_OPTIONS wins
  # over a command's own options and over what a project's CI sets in JAVA_TOOL_OPTIONS, which every JVM reads
  nh_d=$(mktemp -d "${S:?}/tmp/home.XXXXXX") && unset GOPATH GOBIN GOMODCACHE GOCACHE CARGO_HOME CARGO_INSTALL_ROOT \
    GRADLE_USER_HOME NPM_CONFIG_PREFIX XDG_BIN_HOME KUBECONFIG DOCKER_CONFIG CLOUDSDK_CONFIG AZURE_CONFIG_DIR GH_CONFIG_DIR \
    AWS_CONFIG_FILE AWS_SHARED_CREDENTIALS_FILE &&  # where installs and downloads would still go to yours, and your logins
    export XDG_CONFIG_HOME="$nh_d/.config" XDG_DATA_HOME="$nh_d/.local/share" XDG_STATE_HOME="$nh_d/.local/state" &&  # not
    # unset: for root, yarn would take /usr/local/share. And npm's -g and link would go beside its node, whatever the home
    # is (nvm refuses to run with this prefix: a step that calls nvm gets its node by PATH instead)
    export npm_config_prefix="$nh_d/.local" PNPM_HOME="$nh_d/.local/bin" &&
    PATH="$nh_d/go/bin:$nh_d/.cargo/bin:$nh_d/.local/bin:$PATH" &&  # first: a tool that a step installs is the one that
    # a later step runs, not your older copy of it
    export HOME="$nh_d" XDG_CACHE_HOME="$nh_d/.cache" BT_CACHE="$nh_d/npm-cache" && nh_j="-Duser.home='$nh_d'" &&
    export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:+$JAVA_TOOL_OPTIONS }$nh_j" _JAVA_OPTIONS="${_JAVA_OPTIONS:+$_JAVA_OPTIONS }$nh_j"
}
fresh() {  # fresh && RUN, before each run of tests or generators but the gate script's: what one run left can let the next
  # pass. It stops outside a clone of the run, names what changed there since the first run, and makes a new TMPDIR.
  # It does not see an ignored file that is gone, what is in the clone's .git (a tag, a hook), or what is beside the clone
  inbox || return 1
  fr_t=$(git rev-parse --show-toplevel 2> /dev/null) && [ "$(cat "$fr_t/.git/break-test-clone" 2> /dev/null)" = "$fr_t" ] ||
    { echo "NOT IN A CLONE of this run: nothing was run" >&2; return 1; }  # settle's mark: a clone's own path
  fr_m=$fr_t/.git/break-test-ran  # made before the first run in this clone, and never moved
  if [ -e "$fr_m" ]; then
    (cd "$fr_t" && find . -path ./.git -prune -o \( ! -type d -o -empty \) -cnewer "$fr_m" -print0 &&
      git ls-files -z --deleted) > "$fr_m.raw" &&  # and the committed files that are gone
      tr '\n\000' '?\n' < "$fr_m.raw" > "$fr_m.left" ||
      { echo "The clone could not be searched for what changed there: nothing was run" >&2; return 1; }
    [ ! -s "$fr_m.left" ] || { echo "CHANGED IN THE CLONE since its first run, by a run, an install or you (each file: $fr_m.left; without ./ a committed file that is gone)"
      echo "files under each top entry:"
      cut -d/ -f1,2 "$fr_m.left" | sort | uniq -c; echo "and in each directory, the shallowest first:"
      sed 's#/[^/]*$##' "$fr_m.left" | sort | uniq -c | awk '{ print gsub("/", "/"), $0 }' | sort -s -n -k1,1 | cut -d' ' -f2- |
        awk 'NR <= 40; END { if (NR > 40) print NR - 40, "more directories: read the file" }'; } >&2
  else true > "$fr_m" && sleep 1; fi && newtmp  # the sleep: file times can be coarse, and only what is newer is named
}
renewed() (  # names each file of the layer that has a refresh token, is newer than your home's and differs from it: a login
  # of yours that a step in the box renewed. Many services take such a token once: the one in your home is dead then
  case ${BT_BOX-} in "" | agreed) ;; *) echo "NOT LOOKED AT: in the box your home has the layer's files. Run renewed outside it" >&2; exit 1 ;; esac
  cd "$S/home-layer/up" 2> /dev/null || exit 0
  grep -rilE 'refresh[-_ ]?token' . 2> /dev/null | while IFS= read -r re_f; do
    [ ! "$re_f" -nt "$HOME/$re_f" ] || [ ! -f "$HOME/$re_f" ] || cmp -s "$re_f" "$HOME/$re_f" || echo "RENEWED IN THE BOX: $PWD/${re_f#./}"; done
)
undock() (  # undock [SUFFIX]: removes what the run's own compose project has at Docker, and nothing else: what carries Compose's
  # label for it, and the images named after it (an older builder gives them no label, and Compose 1 joins the names with _)
  ud_p=bt${cn%% *}${1-} ud_r=0; ud_l=label=com.docker.compose.project=$ud_p
  docker ps -q > /dev/null || exit
  for ud_i in $(docker ps -aq --filter "$ud_l"); do docker rm -fv "$ud_i" > /dev/null || ud_r=1; done
  for ud_k in network volume; do
    for ud_i in $(docker "$ud_k" ls -q --filter "$ud_l"); do docker "$ud_k" rm "$ud_i" > /dev/null || ud_r=1; done; done
  for ud_i in $(for ud_f in "$ud_l" "reference=$ud_p-*" "reference=${ud_p}_*"; do
      docker image ls --filter dangling=false --filter "$ud_f" --format '{{.Repository}}:{{.Tag}}'; done | sort -u); do
    docker image rm "$ud_i" > /dev/null || ud_r=1; done
  exit "$ud_r"
)
outside() (  # what is new or changed since the run began, by anyone, at places that no clone, TMPDIR or HOME replaces: files
  # and directories, three levels deep. What find says it cannot read was not looked at
  [ -e "$S/started" ] || { echo "NOT LOOKED AT: $S/started is not there" >&2; exit 1; }
  find /tmp/ /var/tmp/ /dev/shm/ -mindepth 1 -maxdepth 3 \( -samefile "$S/." -o -samefile "$CHECKOUT/." \) -prune -o -cnewer "$S/started" -print
)
mkdir -p "$S/tmp" "$S/logs" "$S/git-template/hooks" "$S/git-template/info" && newtmp ||
  { echo "NO LAYOUT: no temporary directory in $S/tmp" >&2; return 1 2> /dev/null || exit 1; }
gitown() (  # the checkout's hooks and configuration, a line each: name, a link's target, mode, owner, group, sum, size
  cd "$CHECKOUT" && w=$(git rev-parse --absolute-git-dir) && CDPATH= cd "$(git rev-parse --git-common-dir)" || exit 1
  set --; for p in hooks config "$w/config.worktree"; do { [ ! -e "$p" ] && [ ! -L "$p" ]; } || set -- "$@" "$p"; done
  [ "$#" -gt 0 ] || exit 0  # none there: find would list all of .git
  { find -L "$@" \( -type f -o -type l \) -exec sh -c 'r=0; for f; do m="" s=""  # -L: only a link to nothing is type l
      [ ! -e "$f" ] || { m=$(ls -ldnL -- "$f" | awk "{ print \$1, \$3, \$4 }"); s=$(cksum < "$f"); } || r=1
      printf "%s\n" "$f $(readlink -- "$f") $m $s"; done; exit "$r"' sh {} + ||
    echo "INCOMPLETE: not every hook or setting could be read"; } | LC_ALL=C sort
)
[ -e "$S/started" ] || {  # the checkout as it was: the time, and each file and directory, NUL after each name
  : > "$S/started.new" && { find "$CHECKOUT/" -name .git -prune -o -print0 > "$S/names" ||
    echo "INCOMPLETE: what could not be listed cannot be named if it goes" >&2; } &&
  gitown > "$S/git-was" && mv "$S/started.new" "$S/started"; }

owned() (  # status 0 if you own the checkout's repository: another user, root too, leaves files its owner cannot change
  cd "$CHECKOUT" && [ -O "$(git rev-parse --git-common-dir)/objects" ] ||
    { echo "NOT YOURS: $CHECKOUT is another user's: write nothing there" >&2; exit 1; }
)

leadsout() (  # leadsout DIR: names each link in a clone, its hooks included, that leads out of it; status 1 if any
  cd "$1" && top=$(pwd -P && echo x) && top=${top%?x} &&
  find . \( -path './.git/*' ! -path './.git/hooks*' \) -prune -o -type l -exec sh -c 'top=$1 bad=0; shift
    for l; do
      to=$({ readlink -m -- "$l" 2> /dev/null || readlink -f -- "$l" 2> /dev/null; } && echo x) &&  # -m: what is not built yet too
        to=${to%?x} || {  # macOS has no -m, and its -f stops at what is not there: the last directory that is, and the rest
        to=$(readlink -- "$l" && echo x); to=${to%?x}; case $to in /*) ;; *) to=${l%/*}/$to ;; esac; r=
        while [ ! -d "$to/" ] && [ -n "$to" ]; do r=/${to##*/}$r; case $to in */*) to=${to%/*} ;; *) to= ;; esac; done
        case $r/ in */../*) to="(cannot be followed)" ;; *) to=$(CDPATH= cd -P -- "$to/" && pwd -P)$r || to="(cannot be followed)" ;; esac; }
      case $to in "$top" | "$top"/*) ;; *) printf "LEADS OUT: %s -> %s\n" "$l" "$to" >&2; bad=1 ;; esac
    done; exit "$bad"' sh "$top" {} +
)
settle() (  # settle DIR: a clone, at the commit it is for, made safe to set up: status 0 only if every step held
  cd "$1" && { ! git config core.hooksPath > /dev/null ||  # a global hooks directory is the checkout's too: its own instead
    git config core.hooksPath "$(git rev-parse --absolute-git-dir)/hooks"; } &&
  [ ! -e "$(git rev-parse --git-path objects/info/alternates)" ] && leadsout . && yours &&
  { [ ! -d .git/lfs ] || find .git/lfs -type f -links +1 -exec sh -c 'for f; do cp -p "$f" "$f.own" && mv -f "$f.own" "$f" ||
    exit 1; done' sh {} +; } &&  # git-lfs hard-links what it takes from the checkout's store: a write here would be one there
  git remote set-url --push origin no-push &&  # a push from here must not reach the checkout, or the host
  git rev-parse --show-toplevel > .git/break-test-clone  # the mark that the gate and `fresh` ask for: no checkout has it
)
mkclone() {  # mkclone NAME [git clone's options]: a clone of $FROM at $S/NAME, at $HEAD_SHA, sharing no git state. Give each
  # its own directory, NAME/clone, as a new checkout has: what a run writes to ../ is there for every clone directly in $S
  mk_n=${1:?mkclone needs a name}; shift
  mk_d=$S/${mk_n%/*}  # what must not be there yet: the clone, or the directory for it to be alone in
  { [ ! -e "$mk_d" ] && [ ! -L "$mk_d" ]; } || { echo "NO CLONE: $mk_d is there already, checked or not: remove it first, unless it holds commits not handed over" >&2; return 1; }
  [ -z "$(git -C "$FROM" config --get-regexp "^remote\..*\.promisor$")" ] || echo "PARTIAL: $FROM has not every older file: what reads the history stops in $S/$mk_n. A whole clone of the host's, as FROM, has them" >&2
  git -c core.hooksPath=/dev/null clone -q --origin origin --no-checkout --no-hardlinks --dissociate \
    --template="$S/git-template" "$@" "$FROM" "$S/$mk_n" &&  # not your template: CI has none, and a link in it leads to you
    { git -C "$S/$mk_n" cat-file -e "$HEAD_SHA^{commit}" 2> /dev/null ||  # a head no branch there leads to
      git -C "$S/$mk_n" -c core.hooksPath=/dev/null fetch -q --no-tags "${FIX:-$FROM}" "$HEAD_SHA"; } &&
    git -C "$S/$mk_n" -c core.hooksPath=/dev/null switch -q --detach "$HEAD_SHA" &&
    mk_x=$(git -C "$S/$mk_n" -c core.fsmonitor=false ls-files --deleted) && [ -z "$mk_x" ] &&  # a partial clone lacks files, and
    settle "$S/$mk_n" && return  # switch ends 0 all the same
  [ ! -e "$mk_d" ] || mv "$mk_d" "$mk_d.rejected.$$"  # out of the way of every later step, and of another try
  echo "NO CLONE: $S/$mk_n was not made, or was rejected: run nothing in it" >&2; return 1
}
recheck() (  # recheck REPO [git clone's options]: a new clone at the last commit of REPO's $B, alone in its directory;
  # in ( ), so that later clones are still of the head under test. It is made from $FROM, as the others are, so it has
  # the same origin/main
  FIX=$1; shift
  HEAD_SHA=$(git -C "$FIX" rev-parse --verify -q "refs/heads/$B^{commit}") || { echo "NO RECHECK: no $B in $FIX" >&2; exit 1; }
  [ "$FIX" = "$CHECKOUT" ] || { st=$(git -C "$FIX" status --porcelain --untracked-files=normal) && [ -z "$st" ]; } ||
    { printf '%s\n' "$st" "NO RECHECK: $FIX has these uncommitted files, or could not be read" >&2; exit 1; }
  n=recheck-$(git -C "$FIX" rev-parse --short "$HEAD_SHA")/clone && mkclone "$n" "$@" && echo "recheck in $S/$n"
)
