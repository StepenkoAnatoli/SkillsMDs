# Probe recipes

<!-- Modified by Fetchproof on 2026-10-20: the kit's old name, Research-Kit, is Fetchproof here, as are the paths and variables that spelled it (ADR-0186). Received baseline: StepenkoAnatoli/SkillsMDs at 3f2d2fc. -->

Shell recipes. Those before "Pinning the commit under test" were run, as written here, during the skill's first complete run (MoonAliza, Linux container, 2026-10-03), except three parts changed on 2026-12-02 after a review: the session layout's install line; the gate script, which now runs every step and exits nonzero when any step fails (and, since 2026-12-23, when its log cannot be written); and the offline probe's control, which now stops the run when the network is reachable; and except `layout.sh` and the fix branch's commands under "Session layout", the count comparison under "Order and flakiness", `summarize.py`'s names for files and the pinned-branch setup's fix commands, added on 2026-12-22 and -23 and run as written then, and what break test 12 of this skill's own pull request changed, on 2026-12-24 (a temporary directory for each run, the order and flakiness loop, the other toolchain's line, the recorder's time limit), and what break tests 13 to 16 and the reviews after them changed (`fresh`, `outside`, `newhome`, `recheck`, clones alone in a directory, the generated-files block, the clone's mark and the gate's, the CI lines, the offline block's home directory, an environment of yours that is active, a build directory that all your checkouts share, the box, the shim's environment in each clone). The three after it are generalized from the second run's scripts (Holdshort, 2026-12-01 and -02); each was run as written in a Linux container on 2026-12-02, as a smoke test, not against every edge case: the pinning recipe (but for its clone's git template and remote name, added on 2026-12-24 and -25) against a live pull request and with its API answers made to fail or differ; the shim and its check with tests started directly and through `make`, a worker started with `-S`, two roles one start fits, too few starts for a role's count, a console script, a failing test under `set -e`, the neutral shim, a shim that kept an API and no fresh directory; the recorder with a test that signals a child, a missing pid, signal 0, an object whose integer value changes between conversions and an argument that is not an integer, from a forked child, from a signal handler during its own calls, and with its log unopenable. Adapt names and runners to the project; keep the shape. `$S` is one absolute scratch directory outside the checkout that holds every throwaway clone, cache and log.

## Session layout

```sh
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
export TURBO_API=http://127.0.0.1:1 TURBO_TOKEN=none; unset TURBO_CACHE  # nothing answers there: Turborepo stores what a probe
# built in the cache that your team shares, with --force too; and where a script names the server itself (--api), that token is
# refused. One that gives a token too (--token) still writes there: ask before it runs. TURBO_CACHE=local:rw would do it all
# from 2.3 on, but not beside --no-cache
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
```

```sh
mkclone probe/clone &&                                # probes
  mkclone node22/clone &&                             # a second toolchain
  mkclone autocrlf/clone -c core.autocrlf=true ||
  { echo "STOP: no setup, probe or gate until each clone is made" >&2; false; }
```

All that runs in a clone, its setup first of all, runs in the box:

```sh
. "$S/layout.sh" && boxed <<'END'
cd "$S/probe/clone" && npm_config_cache="$S/npm-cache" npm ci
END
```

`fresh`, `newhome` and the rest are there in such a script, and `fresh` and the gate script stop outside the box. A step
that ends on `Read-only file system` was about to change something outside `$S`: it needs a place of its own (below), or it
is not run, and the report says so. Never run it outside the box. Outside it runs only what writes to the checkout on
purpose (the hand-over, the fix commands of the pinned-branch setup, the report), and nothing of the project's but a step
that the user agreed to run in the checkout itself (SKILL.md, section 0, item 3).

One box at a time. It is the containment that section 2 asks for: what a script starts, a build's daemon too, ends with
it, so what must run together goes in one script. `BOX BUSY` names the process that has one open: wait for it, or end it
and all that is in it with `endbox`, not with `kill` and that number, which can name another process by then.

The box has the user's network and sockets. A service that a step of the gate uses there can be the user's, with their data:
a test writes to it, and passes on it though the run's own did not start. So before each run, not only the first, look
whether something is there already that the project's files, scripts and tests use, with the values that your shell gives
their variables: at each port (`bash -c 'exec 3<> /dev/tcp/localhost/PORT'` has status 0 where something listens) and each
socket file; where the project names none, or a probe unsets what names it, at the usual one of the client (PostgreSQL,
MySQL, Redis). Where something is there, the steps that use it are run only with the user's yes, told that they can change
it and empty it. Without it they are not run, and the report says so. Nor is a test run whose own service did not start:
`must`, in the gate script, ends the gate there, and with `free` where one of theirs has come up since the
look, or one that an earlier run left is still up: one gate to a box, and with Docker, `undock` after each.

The box does not hold Docker. What its daemon does for a run is done outside, where the user's containers, volumes and files
are. So, unless the machine is disposable, a step that uses Docker (Compose, a tool that starts containers) is run only with
the user's yes, asked before the first run, as where there is no box. Tell them what the project's files, scripts and tests
give Docker that can be theirs too:
- each port, and each name of a container, a volume, a network or an image;
- each name of a Compose project that wins over the run's: `-p`, a `COMPOSE_PROJECT_NAME` that a script or a Makefile sets,
  and, where a tool empties the environment of the tests (tox), the file's `name`, or if it has none, the name of the directory
  that the compose file is in: `docker` for `docker/compose.yml`, as in the user's checkout, `clone` for one at a clone's top;
- each directory outside the clone that a container mounts: it is written to, and made in their real home if it is missing.

Without the yes these steps are not run, and the report says so. Say there too what a pass can rest on: for a new clone
Docker still has its build cache and the images it fetched, and in the offline probe it still has its network.

After each run with Docker, outside the box, `undock` removes what the run's own compose project has there, an image that
the next clone would take for its own too, and nothing else. What else a run made there (`docker run`, `docker build`, a
project of another name, an `image` with a name of its own that an older builder made) is removed by its id, once the user
has seen it: the next clone would run its images. A gate that starts two projects gives the second a name of its own,
`COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME}b` for that step, and has `undock b` too. An empty home
has none of the user's Docker contexts, so before `newhome`:
`export DOCKER_HOST="$(docker context inspect -f '{{.Endpoints.docker.Host}}')"`.

The box hides the registries of Gradle's, mvnd's and Kotlin's daemons, so that a build there does not go
to one of yours that runs already: in their usual places, and in those that `GRADLE_USER_HOME` and `XDG_DATA_HOME` name, not
where a property names another. So before the first build with one of these, in the clone:

```sh
{ env; cat ~/.m2/mvnd.properties "${GRADLE_USER_HOME:-$HOME/.gradle}/gradle.properties" gradle.properties; } 2> /dev/null |
  grep -E 'daemon\.registry\.base|mvnd\.(registry|daemonStorage)|runFilesPath'
```

Where that prints a line, build nothing until the user has ended those daemons (`gradle --stop`, `mvnd --stop`; Kotlin's by
its process), and say so in the report.

What a run meets only because of the box is not the project's failure: `Read-only file system`; `Invalid cross-device link`,
for a rename or a hard link between `/tmp` and `$S`, or of a directory that your home had before; a shell as process 1;
and, for an ordinary user, a program that needs its set-uid bit (`sudo`; `newuidmap`, which rootless Podman and Buildah
call): a step that needs one is not run, and the report says so; and root's files shown as nobody's, on which `ssh` can refuse the system's own settings (`Bad owner
or permissions`): this leaves those out, `export GIT_SSH_COMMAND="ssh -F $([ -e ~/.ssh/config ] && echo ~/.ssh/config || echo none)"`.
`$S/home-layer` takes a copy of each file of your home that a run changes or only touches, a whole Go build cache for one:
keep `$S` off a small tmpfs. A login of yours that a step renews is renewed there alone, or nowhere where the box cannot
write its file, and yours can be dead by then. So no step that uses such a login (a cloud's or a host's command-line tool)
is run with your home: it gets an empty one (`newhome`) and a login that the user makes for the run, or it is not run, and
the report says so.
A service that listens at a socket three or more directories down in your home is not reached (git's credential cache).

`NO BOX` comes where the system gives no mount namespace (macOS, most containers, a Linux that restricts them). Then
nothing but the rest of this section keeps a clone's install out of your own tools, and that does not see every way that
a tool can be set up: a known limit. Ask the user before anything runs in a clone, and tell them so. With their yes, or on
a disposable machine that holds nothing of theirs, `export BT_BOX=agreed` in each shell, which lets `fresh` and the gate
script run; without it nothing is run in a clone, and the report says so. `boxed` only starts RUN then: it neither ends what a
run leaves nor keeps two runs apart. Section 2 of SKILL.md says what a run without a containment needs.

Each clone gets its own install, with its cache under `$S` (`npm_config_cache="$S/npm-cache" npm ci` in the clone). The first run linked the checkout's `node_modules` into a clone instead; a link lets a probe or an install script write into the user's checkout, and lets a clean-checkout probe pass on the checkout's state, so it is not used. A project that installs into a Python environment gets one for each clone, made in it (`python3 -m venv .venv && echo '*' > .venv/.gitignore`, which keeps it out of `git status` as Python 3.13 does itself, before Poetry's first install too; with conda, unset `PIP_REQUIRE_VIRTUALENV` for it), never yours.

A build directory that your Cargo configuration gives to all your checkouts (`build.target-dir`, `build.build-dir`) does
what the variables that `layout.sh` unsets do: a broken head's tests pass on another clone's build, and your own next
build runs a clone's code. So in each clone of a Cargo project, before its first build, `cargo metadata --no-deps
--format-version 1`, in the directory where the gate runs cargo, must name a `target_directory`, and a `build_directory` where it names one, inside the clone. Where
one is outside, export `CARGO_TARGET_DIR` and `CARGO_BUILD_BUILD_DIR`, both as `target` in the `workspace_root` that it
names, in every shell that works on that clone, after `layout.sh`. Any other variable of yours that gives all your
checkouts one place for an install or a build (`env | grep '=/'`) is unset there too, and so is any that leads into the
checkout (`env | grep -F "$CHECKOUT"`: a `--require` in `NODE_OPTIONS`, say): a clone would run its code.

`UNSET in this shell` names each such variable that you had. Where the gate reads one of them, or calls a tool of the
environment by its name (`pytest`, not `uv run pytest`), each clone gets one of its own, in every shell that works on it,
after `layout.sh`: `export VIRTUAL_ENV="$PWD/.venv" UV_PROJECT_ENVIRONMENT="$PWD/.venv" PATH="$PWD/.venv/bin:$PATH"`, or
`export CARGO_TARGET_DIR="$PWD/target"`, in the project's directory of that clone. Where `UV_PYTHON` named the Python that
the project is to have, the clone's environment is made with it (`uv venv --python` and that path). `YOURS` says that
`python` still leads to an environment of yours, by pyenv's shims, say: no clone is made until it does not. `NO PIP HERE`
is the answer of a bare `pip` where the clone's environment has none, as uv's have not (`uv venv --seed`, or `uv pip`).
A step that names your place by its path
(`/target/debug/app`) runs what is in yours, and passes on it: search the gate's commands and scripts for each path that
`UNSET` or `cargo metadata` named, and report such a step as not run. So too one that names the checkout by its own full path,
as projects that live in a container do (`/app/...`): before anything is installed there,
`git -C "$S/probe/clone" grep --no-index -nIwF -e "$CHECKOUT" -e "-I$CHECKOUT" -e "-L$CHECKOUT" -e "-C$CHECKOUT"` finds
it, in a copied `.env` and in submodules too, but not one spelled `~/...` or through a link; `./app/...` is listed as well.

`layout.sh` looks at variables and PATH, not at what your tools' own configuration says (`uv.toml`, `pip.conf`,
`.yarnrc`). In the box, an install that would go to yours stops, or, where that is in your home, goes to `$S/home-layer`. Without it, ask each installer that the gate calls where
it would write, with the options that the gate's own step gives it (`--system`), and go on only where all that it names is
in this clone, or in the new home:
- in each clone, once its environment is made and before anything is installed:
  `uv pip install --dry-run -v -r /dev/null` (an `environment at`, a `--target`, a `--prefix`), `pip config list` (any
  setting that is a path), `poetry env info -p`;
- in the ( ), after `newhome`, for what the gate installs globally: `npm prefix -g`, `yarn global dir` and
  `yarn global bin`, `pnpm root -g` and `pnpm bin -g`, `gem env`.

For uv, `export UV_PYTHON="$PWD/.venv/bin/python"` in that clone sends it there (it holds for every uv command after it:
not where a part of the project pins another Python); any other gets its place by an option or a variable of its own. Where
that cannot be, the step is not run, and the report says so.

A clone made so shares no object file, configuration or hooks directory with the checkout, where a worktree shares all
three, so an install script that sets `core.hooksPath` or writes a hook writes only the clone's. The clone that "Pinning
the commit under test" makes from the host has not been through `mkclone`: run `settle "$S/clone"` after its
`git checkout --detach`, before any setup in it.

A clone is not a sandbox, and the box is none for hostile code: what runs there has your permissions, reads what you can
read, uses the network and your services, and writes in `/tmp`. A link that is named `LEADS OUT` leads a script that writes
through it to the file at its end, which the box protects only where that is not in one of those places. `mkclone`
then renames the clone and returns 1. It looks at the links as they are then: a setup step can bring more (submodules),
or turn a directory that a link leads to into a link of its own. Run `leadsout .` in the clone after such a step.
A link to a toolchain is no reason to stop (a virtual environment's `bin/python` is one, in every Python project); a new
link to anything else outside `$S` is: run nothing more in that clone. A filter that the user's global git configuration
names (git-lfs's, for one) runs at the checkout of a clone, as in any clone they make.

Do not work on a checkout that another user owns (you are root, say): git refuses to read it, "dubious ownership", and
where it does not, even a `git status` can leave a file there that its owner cannot use. Work from a copy that you own:
the host's clone, or one that the user makes for you. `CHECKOUT` is that copy then, and the fixes go to the user as a
bundle (below). The end of the run then looks at the copy: look at the user's own checkout too, `find /their/checkout/
-name .git -prune -o -cnewer "$S/started" -print` (a deleted file shows as its directory), or say in the report that it
was not looked at.

A clone's `origin/main` is the checkout's own `main`, which can be behind the host's or ahead of it. Where a step of the
gate compares with it (changed files, affected packages), give each clone the host's first: `git -C "$S/probe/clone" fetch
-q --no-tags https://github.com/OWNER/REPO +refs/heads/main:refs/remotes/origin/main`. A submodule whose `url` in
`.gitmodules` is relative (`../lib.git`) is looked for beside the checkout too, not on the host: give each clone the host's
address before its setup, `git -C "$S/probe/clone" remote set-url origin https://github.com/OWNER/REPO` (pushes stay closed).

The fixes go on a branch of a clone of their own, which starts at the head under test:

```sh
mkclone fix/clone && cd "$S/fix/clone" && git switch -q -c "$B" && git log -1 --format='fixes start at %H' &&
  for k in user.name user.email; do if v=$(git -C "$CHECKOUT" config "$k"); then git config "$k" "$v"; fi; done &&
  git config commit.gpgsign false  # a signature is the user's own to give: the report says that these commits have none
```

Commit there in the box too, `boxed git commit -m "..."`: a commit runs the hooks that the clone's setup can have put there.
So can `revert`, `switch`, `checkout`, `merge`, `rebase` and `bisect`: in a clone that is set up, each of them goes in the box.
So does every other git command there but the hand-over's and the bundle's: the setup can have given the clone filters and
drivers of its own, which `add`, `status`, `diff` and `reset` run. `recheck` is a function: `echo 'recheck "$S/fix/clone"' | boxed`.
A fix that changes a file which git-lfs keeps is not made: no fetch, bundle or `recheck` carries its content. It is reported,
with the changed file beside the report.

A later shell goes back to that clone with `cd`, not with `mkclone`. What earlier runs left can let a fix's repro
pass: in the clone, beside it, or in your home directory. So once the fix is committed there, `recheck "$S/fix/clone"`
(in the pinned-branch setup, `recheck "$CHECKOUT"`), set up the clone that it names, and run the repro in it with an
empty home: `fresh && (newhome && REPRO)`. A set-up step that keeps things at home (Maven's `install`, a browser for the
tests) goes in there too, after `newhome`. For a finding of the autocrlf clone, `recheck "$S/fix/clone" -c
core.autocrlf=true`. Where the repro fails there, and not for want of such a step or of something of yours (see after
`final`, below), revert the fix. After each commit on that branch that passed so, and each revert, corpus or report
commit, hand it over. This adds or fast-forwards that
one branch, runs no hook from a hooks directory, and leaves the checkout's files, index, current branch, hooks and
configuration as they were (a hook that the user's git configuration defines as a command, where their git has such
hooks, may still run):

```sh
owned && git -C "$CHECKOUT" -c core.hooksPath=/dev/null fetch -q --no-tags --no-recurse-submodules --no-write-fetch-head \
  --no-auto-maintenance "$S/fix/clone" "${B:?}:${B:?}"
```

It fails, and changes nothing, where the user's repository has a branch of that name that is not an ancestor: choose
another name, never `+` or `--force`. So it does where the user has that branch out: give them the file described next.
Where `owned` stops it, or the checkout is a copy made for you, give the user a file instead, kept with the report, not
under `$S`: `git -C "$S/fix/clone" bundle create /path/to/fixes.bundle "$B"`, and the command that takes it, `git fetch
/path/to/fixes.bundle BRANCH:BRANCH`, or with that branch out, `git pull --ff-only /path/to/fixes.bundle BRANCH` (in the
pinned-branch setup, the fixes are in the copy: `git -C "$CHECKOUT" bundle create`). The final gate's fresh clone is of
the branch as handed over, or of `fix/clone` where a bundle was (where no fix was kept, there is none: `mkclone
clone-final/clone` gives the head under test):

```sh
final() (  # final REPO: a clone of REPO's branch $B; in ( ), so that later clones are still of the head under test
  FIX=$1; HEAD_SHA=$(git -C "$FIX" rev-parse --verify -q "refs/heads/$B^{commit}") &&
    { [ ! -e "$S/fix/clone" ] || [ "$HEAD_SHA" = "$(git -C "$S/fix/clone" rev-parse "refs/heads/$B")" ] ||
      { echo "$FIX has another $B, not the one of fix/clone" >&2; false; }; } && mkclone clone-final/clone &&
    git -C "$S/clone-final/clone" log -1 --format='the final gate runs on %H' || { echo "NO FINAL CLONE of $B" >&2; exit 1; }
)
final "$CHECKOUT"  # after a bundle: final "$S/fix/clone"
```

The clean-checkout probe and the final gate are the gate script (below, saved as `$S/gate.sh`) with an empty home, each in
a clone alone in its directory, set up as every clone, but for the steps that keep things at home, which go after
`newhome`: `(newhome && { rc=0; L="$S/logs/clean" sh "$S/gate.sh" || rc=$?; ls -A "$HOME"; exit "$rc"; })`, and
`L="$S/logs/final"` for the final gate. What a run needs of yours from your home, a tool or a git identity, give by a
variable of its own, set before `newhome` (`RUSTUP_HOME`; `GIT_AUTHOR_NAME` and its like). A tool that
keeps its runtimes at home, as uv does, can take another one there without failing: the install's log says which. Five
things still lead to your own: PATH, with the tools in your home (`~/.local/bin`, `~/.cargo/bin`), which come after the
new home's: ask `command -v`, in the ( ), for each command that the gate calls. A tool found in your home that the
project neither declares nor installs is a finding; one that a step of the gate installs must be found in the new home, or in the clone where the step installs it there:
where it is not (bun's go to `.cache/.bun/bin` there), run the gate again in a new clone with that directory of the new
home first on PATH, set after `newhome`; a
program that asks the account for its home (ssh, for one; not a JVM, which `newhome` tells the new one, and which says so
on its standard error, `Picked up ...`: a test that fails on that line, or because it sets `user.home` itself, fails for
the probe's reason); a project that names a place itself
(`-Dmaven.repo.local`, or an `_JAVA_OPTIONS` of its own); a toolchain that installs beside itself, whatever the home is (`gem install`; npm's go to `.local` in the new home):
give it a place in the ( ), `export GEM_HOME="$HOME/.gem" PATH="$HOME/.gem/bin:$PATH"; unset GEM_PATH` (Ruby's own directory is read all the same, as `rake` and `minitest` are in it: a gem that you installed there would do for the clone's, and `gem list` shows it); and a variable that names a place for installs, downloads or
builds, other than Go's, Cargo's, Gradle's, npm's and pnpm's, which `newhome` sees to (`env | grep '=/'` shows them). Unset such a variable
or option in the ( ); where no step of the gate installs or builds there, it is enough to say in the report that a pass can rest on
what is there. The `ls` shows what the run kept in the new home (`.m2`,
`.gradle`). Where a tool that keeps things at home left nothing there, find the place it used, or say in the report that a
pass can rest on your own.

Before the clean-checkout probe and the final gate, see what is new at fixed places since the run began, and move away what
the project's runs made there (not what was there before, nor a running service's files): a pass can rest on it, new clone
or not. It can rest on what was there before the run too, which this does not name: a fixed place that the search of the
tests found goes in the report, whatever this prints.

```sh
outside
```

At the end of the run, this names each file and directory of the checkout that changed since `layout.sh` was first read,
and each that is gone, ignored files and files the user had already edited included, which `git status` does not show
(in `.git`, only the hooks and the configuration are looked at); a newline in a name is shown as `?`. Each is explained
in the report: the run's doing, or the user's own.

```sh
find "$CHECKOUT/" -name .git -prune -o -cnewer "$S/started" -print0 | tr '\n\000' '?\n'
gitown > "$S/git-end"; diff "$S/git-was" "$S/git-end"  # < as it was, > as it is; nothing where nothing changed
! grep '^INCOMPLETE: ' "$S/git-was" "$S/git-end"  # one of these: not everything was compared, and the report says so
xargs -0 sh -c 'for f; do [ -e "$f" ] || [ -L "$f" ] || printf "GONE: %s\000" "$f"; done' sh < "$S/names" | tr '\n\000' '?\n'
renewed  # and again before `$S/home-layer` is removed, where a box was open since
```

`renewed` names what a step renewed all the same; it does not know every login. Show the user each name before `$S/home-layer`
is removed: the login in their home can be dead, and the file named has a newer one. They log in again, or take it from there
themselves: never copy the file over theirs, which can have a newer login than it, or other settings. With no answer, leave
`$S/home-layer` where it is, and say so in the report.

## The declared toolchain, installed session-locally

When the declared version is not on the machine and a version manager is available, install into a directory under `$S` and put it first on `PATH` for the run only. Nothing global changes.

```sh
export NVM_DIR="$S/nvm"; mkdir -p "$NVM_DIR"; . /path/to/nvm.sh
nvm install 24.21.0                              # the version in .node-version
export PATH="$NVM_DIR/versions/node/v24.21.0/bin:$PATH"
```

Record in the report that the environment lacked the version and that it was installed for the run.

## A gate script

One script runs the gate and leaves a per-step log and exit code, so the same command serves baseline, probes and the final check.

```sh
[ -n "${BASH_VERSION-}" ] || [ ! -f "$0" ] || ! command -v bash > /dev/null || exec bash "$0" "$@"  # by bash, where there
# is one: dash sends a step that has &> to the background, where its failure is not seen
[ -n "${BT_BOX-}" ] || { echo "NOT IN THE BOX: nothing was run. Start this with boxed, of layout.sh" >&2; exit 2; }
[ "$(cat .git/break-test-clone 2> /dev/null)" = "$(pwd -P)" ] ||  # as mkclone, or settle, marks each clone, at its top
  { echo "NOT IN A CLONE of this run: nothing was run" >&2; exit 2; }
: "${L:?set it to a directory under \$S/logs that is not there yet}"
mkdir "$L" || exit 2                   # new: no earlier run's log in it
mkdir "$L/tmp" && TMPDIR=$(CDPATH= cd "$L/tmp" && pwd) || exit 2; export TMPDIR  # new too: no earlier run's files
export CI="${CI:-true}"                # as in layout.sh
GATE=0
say() {  # in a ( ), so that a reader that stops reading does not stop the gate; a run without its record is not green
  (printf '%s\n' "$1") 2> /dev/null; printf '%s\n' "$1" >> "$L/gate.log" || { GATE=1; echo "gate.log NOT WRITTEN" >&2; }; }
step() { name=$1; shift; say "### $name: $*"
  hash -r                              # a tool that a step has just installed, not the one this shell found before
  rc=0; "$@" > "$L/$name.log" 2>&1 || rc=$?; say "### $name rc=$rc"
  [ "$rc" = 0 ] || GATE=1; }           # every step runs and is logged; any failure fails the gate
must() { step "$@"; [ "$rc" = 0 ] || { say "### $1 failed: NOTHING AFTER IT WAS RUN"; say "### gate rc=1"; exit 1; }; }
# for a step that starts a service of the run's own, and fails where that is not up: the tests would go to one of the user's.
# Just before it, `must free5432 free 5432`, with its port: a start script can take a service that is up already for its own
free() { command -v bash > /dev/null || { echo "no bash here: nobody has looked at port $1" >&2; return 1; }
  ! bash -c "exec 3<> /dev/tcp/localhost/$1"; }
if h=$(git rev-parse HEAD) && st=$(git status --porcelain); then
  say "### commit $h, $(printf '%s' "$st" | grep -c .) files changed, in $PWD"
else GATE=1; say "### commit and changed files NOT KNOWN: git cannot read the clone, in $PWD"; fi
m=.git/break-test-ran; { [ ! -e $m ] && [ ! -e $m.gate ]; } ||
  say "### NOT A NEW CLONE: a gate or tests ran here before; a pass can rest on what they left"
true > $m.gate || { GATE=1; say "### $m.gate could not be made"; }  # now: a gate cut short leaves its build too
# not the user's cache, which can have what the registry no longer gives; under `newhome` a new one: what earlier runs
# fetched with the user's token or registry would hide here that a clean machine cannot
step install   npm ci --cache "${BT_CACHE:-$L/../npm-cache}"
step prepare   node scripts/prepare-fetchproof.mjs
step typecheck npm run typecheck
step lint      npm run lint
step build     npm run build
[ -e $m ] || { true > $m && sleep 1; } ||  # `fresh` names what changes in the clone from the first gate's tests on
  { GATE=1; say "### $m could not be made"; }
step test1     npx vitest run --reporter=json --outputFile="$L/tests1.json" --reporter=default
say "### gate rc=$GATE"
exit "$GATE"                           # the script's own exit status is the gate's
```

## Baseline and comparison by failure set

Save the set of failing test identifiers per run and compare sets, never counts.

```python
# summarize.py <json> [out.txt]: prints totals, writes sorted "file::full test name" per failure,
# and "file (the file)" for one that failed with no failed test: it did not load, or a hook failed. Run it in the top
# directory of the clone the tests ran in: files are named from there, so that two clones' sets compare. A newline in a
# name is written \n, and a backslash \\, so that no two names are written alike
import json, os, sys
f = json.load(open(sys.argv[1])); names = []
for t in f["testResults"]:
    fn = os.path.relpath(t["name"])
    failed = [fn + "::" + a["fullName"].replace("\\", "\\\\").replace("\n", "\\n") for a in t["assertionResults"] if a["status"] == "failed"]
    names += failed or [fn + " (the file)"] * (t["status"] == "failed")
print(f["numTotalTests"], f["numPassedTests"], f["numFailedTests"])
if len(sys.argv) > 2: open(sys.argv[2], "w").write("".join(n + "\n" for n in sorted(names)))
```

```sh
# LC_ALL=C: the order summarize.py wrote them in
LC_ALL=C comm -13 baseline-fail.txt probe-fail.txt    # new failures under the probe
LC_ALL=C comm -23 baseline-fail.txt probe-fail.txt    # baseline failures the probe made pass (also a signal)
```

Run three baseline runs and `diff` the three files; identical files mean that none was seen to be intermittent.
The sets hold failed tests and files. What else fails the test step (an unhandled error, a coverage threshold, a hook in a
file whose tests failed too) is only in the step's log: where the baseline fails already, compare the errors in the logs
as well, since the exit status is the same.

## Order and flakiness

```sh
# --retry=0: a configured retry would hide the failures looked for here; so does one written on a test itself: switch it
# off in the clone too, or say that it was on
fresh && npx vitest run --retry=0 --sequence.shuffle --sequence.seed=1
fresh && npx vitest run --retry=0 --sequence.shuffle --sequence.seed=20261003
mkdir "$L" && {  # L: a new directory under $S/logs, or nothing is run or counted; summarize.py: the one above
  for i in $(seq 1 10); do rc=0
    fresh && npx vitest run tests/a.test.ts tests/b.test.ts --retry=0 --reporter=json --outputFile="$L/t$i.json" || rc=$?
    python3 -I "$S/summarize.py" "$L/t$i.json" "$L/flaky$i.txt" || rc="$rc, no report"
    [ "$rc" = 0 ] || [ -s "$L/flaky$i.txt" ] || echo "(the run itself: exit $rc)" > "$L/flaky$i.txt"; done
  echo "$(ls "$L" | grep -c '^flaky') of 10 runs are on record; how many of them each failure appeared in:"
  for f in "$L"/flaky*.txt; do sort -u "$f"; done | sort | uniq -c | sort -rn; }
```

Run one suite at a time on the machine. If two must overlap, any new failure is reproduced alone before it counts.

Whether a check that runs only sometimes now runs less often (SKILL.md section 2, *Intermittent execution*): how often
chance alone would give a fall at least this large if the change made no difference, from the four counts (a one-sided
Fisher exact test):

```sh
python3 -I -c 'import sys; from math import comb
a, n, b, m = map(int, sys.argv[1:])  # it ran in A of N runs of the untouched code, and in B of M of the changed
if not (0 <= a <= n > 0 and 0 <= b <= m > 0): sys.exit("not counts: A of N, B of M")
p = sum(comb(m, k) * comb(n, a + b - k) for k in range(b + 1) if k <= a + b) / comb(n + m, a + b)
print(round(p, 4), "weakened" if p <= 0.05 else "not shown")' 20 30 10 30
```

It prints `0.0097 weakened`: with no real change, a fall this large or larger comes about 1 time in 100. At 0.05 or less,
before rounding, it says `weakened`: treat the gate so. That is evidence that the check runs less often, not proof, and it does not say why. The test
takes the runs to be independent and alike but for the change, so alternate the two, give each run a fresh state, and
look for what else differs between them (a warm cache, the machine's load, the time of day) before blaming the change.
`2 3 1 3` gives `0.5`, `20 30 18 30` gives `0.3946` (a fall, unresolved), and `3 3 0 3` gives `0.05`, the least that
three runs of each can give.

Extended once, to 60 of each, when the first 30 leave a fall unresolved, the comparison finds a true fall from 9 in 10
to 1 in 2, or from 2 in 3 to 1 in 3, more than 19 times in 20, and one from 5 in 10 to 4 in 10 about 3 times in 10
(computed exactly). A check that did not change is called weakened about 1 time in 20 and left unresolved about 1 time
in 4. That is for each such check: with three of them, about 6 in 10 fixes that change nothing leave at least one
unresolved. No fall in the counts is therefore no proof that there is none: report the counts.

## Timezone, locale, bare environment, limits

```sh
# +1400, then -0330 or -0230: +0000 is a zone that is missing here, but for programs with zones of their own (Node)
for z in Pacific/Kiritimati America/St_Johns; do TZ=$z date +%z; done
locale -a | grep -iE '^de_DE\.utf-?8$' || echo "no de_DE here: NOT PROBED, but for programs with locales of their own (Node)"
fresh && TZ=Pacific/Kiritimati LANG=C LC_ALL=C npx vitest run
fresh && TZ=America/St_Johns LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8 npx vitest run
# HOME below a file: not even root can make it. A read there answers ENOTDIR, where a missing home answers ENOENT: a
# failure that a HOME which is only absent does not give is this probe's own. TMPDIR stays, or the tests write in /tmp
fresh && env -i PATH="$PATH" TMPDIR="$TMPDIR" CI="$CI" COMPOSE_PROJECT_NAME="$COMPOSE_PROJECT_NAME" HOME="${S:?}/layout.sh/none" npx vitest run
fresh && ( ulimit -n 256 && NODE_OPTIONS=--max-old-space-size=512 npx vitest run )
```

## No network, loopback up

`unshare -rn` gives a network namespace with no external route, but its loopback interface starts **down**. Tests that use a local fake server then fail for a reason the project does not have. Bring `lo` up first (no `ip` binary needed):

```python
# lo-up.py
import socket, fcntl, struct
IFF_UP, SIOCGIFFLAGS, SIOCSIFFLAGS = 1, 0x8913, 0x8914
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); ifr = struct.pack('16sh', b'lo', 0)
flags = struct.unpack('16sh', fcntl.ioctl(s, SIOCGIFFLAGS, ifr))[1]
fcntl.ioctl(s, SIOCSIFFLAGS, struct.pack('16sh', b'lo', flags | IFF_UP))
```

```sh
fresh && ( newhome || exit 2  # a download that an earlier run kept would hide here.
# Where the install step keeps things at home (Go, Cargo, Maven, a browser for the tests), run it again at this line, while
# still online: without them, or without a tool of yours that lives at home, the run fails for the probe's reason.
# Use a clone that has had its install and nothing else: where the gate ran, a step that fetches once has its file already
unshare -rn bash -c "python3 $S/lo-up.py || exit 2
  command -v curl >/dev/null || { echo 'NOT PERFORMED: no curl for the control'; exit 2; }
  if curl -sS --max-time 5 https://registry.npmjs.org/ >/dev/null 2>&1; then echo 'NOT PERFORMED: the network is reachable'; exit 2; fi
  echo offline: the report goes to $TMPDIR/offline.json; node scripts/prepare-fetchproof.mjs && npx vitest run --reporter=json --outputFile=$TMPDIR/offline.json" )
```

For an ordinary user these tests run as root of a namespace, who may read a file of mode 000, and whom a test can skip: run
what fails or is skipped here alone again under `unshare -r`, which leaves the network. What stays is this probe's own.

The `curl` line is the control that the probe is actually offline: if it reaches the registry, nothing else runs. `npm ci --offline --cache "$S/emptycache"` fails for every project (`EAI_AGAIN`) and is not informative; what matters is whether provisioning and tests work once dependencies are installed.

## Another toolchain

```sh
# a version outside package.json#engines; the clone is named, since npm ci anywhere else replaces the node_modules there
(cd "${S:?}/node22/clone" && export PATH="/opt/node22/bin:$PATH" && node --version && npm ci --cache "$S/npm-cache" && ... full gate ...)
```

Success here is a finding (the constraint is not enforced). The fix, `engine-strict=true` in a repository `.npmrc`, is verified both ways: the unsupported version must now fail at install with `EBADENGINE`, and the declared version must still install, twice.

## Generated files and line endings

```sh
fresh && true > "$TMPDIR/at" && was=$(git rev-parse HEAD) && sleep 1 && {  # in the throwaway clone, or nothing is run
  g() { git -c core.excludesFile=/dev/null "$@"; }  # with the project's ignore rules alone: CI does not have yours
  node scripts/generate-research-fixtures.mjs --inventory-only && node --import tsx scripts/capture-collector-golden.ts; rc=$?
  find . -path ./.git -prune -o ! -type d -cnewer "$TMPDIR/at" -print | g check-ignore --stdin | sed 's/^/WRITTEN, BUT IGNORED: /'
  [ "$rc" = 0 ] && g diff --exit-code "$was" && st=$(g status --porcelain --untracked-files=normal) && [ -z "$st" ] ||
    { g status --porcelain --untracked-files=normal; echo "DRIFT, or a generator that failed" >&2; false; }; }  # against
  # the commit it started from: a generator can commit what it writes
```

A file that the project has git ignore is not drift, since it is not meant to be committed, and does not change the
status: it is named because no new clone has it, and the clean-checkout probe shows whether the build needs it.

```sh
git -C "$S/autocrlf/clone" ls-files --eol | awk '{print $2}' | sort | uniq -c   # how many files became CRLF
```

Then run, in the autocrlf clone, every check that hashes or byte-compares committed files.

## Fix application in the pinned-branch setup

Verify the fix in a clone, then make a patch of it and read it. Stage nothing in the clone before; where the fix puts a
directory in a file's place, or a file in a directory's, name what it removes first:

```sh
set -- scripts/x.mjs  # every file the fix adds, changes or deletes, from the top of the tree
git -C "$S/probe/clone" update-index --add --remove -- "$@" &&
  git -C "$S/probe/clone" diff-index --cached --binary --no-ext-diff HEAD -- "$@" > "$S/fix.patch" &&
  [ -s "$S/fix.patch" ] && cat "$S/fix.patch" || { echo "NO PATCH" >&2; false; }
```

This commits that patch on the branch `$B`, and applies it to the files of the checkout. The commit is made from the
patch, in an index of its own, so nothing the user has staged, or saves meanwhile, gets into it. It is refused, and
changes nothing, where the user has changed one of those files, staged or not: give them a copy of the patch with the
report instead, and take the fix out of the clone before the next one (`git -C "$S/probe/clone" reset -q --hard && git
-C "$S/probe/clone" clean -fdq`). Where git stops halfway (a file that cannot be written), what it wrote is removed,
what it deleted is put back, and what is still different is shown (a directory it made can stay). Ask the user not to
save one of those files, switch branches or commit there while it runs. If a branch is switched or a commit made all the
same, the commit is on `$B` or not made, never on
another branch, and the patch is taken back from the files, unless the branch that is out has it. The status says
whether the fix was committed.

```sh
set -- scripts/x.mjs  # the same files again: this may be another shell
co() { git -C "$CHECKOUT" -c core.hooksPath=/dev/null "$@"; }  # the user's hooks can build, reformat or stash there
on_b() { [ "$(co symbolic-ref -q HEAD)" = "refs/heads/$B" ]; }
oid() { if [ -L "$CHECKOUT/$1" ]; then readlink -n -- "$CHECKOUT/$1" | co hash-object --stdin; else  # oid FILE NAME: what
  co hash-object --path="$2" -- "$1" 2> /dev/null; fi; }  # FILE holds, as git would store it under NAME
put_back() {  # git deletes the old files, then writes the new: what holds the fix is git's own, and goes; the old come back
  for f; do
    n=$(co rev-parse -q --verify "$new:$f") && [ "$(oid "$f" "$f")" = "$n" ] || continue
    d=$(mktemp -d "$CHECKOUT/$f.break-test.XXXXXX") || continue; a=${d#"$CHECKOUT/"}/was
    mv -- "$CHECKOUT/$f" "$d/was"  # aside, into a directory of its own, and looked at again: the user can have saved the
    if [ "$(oid "$a" "$f")" = "$n" ]; then rm -f -- "$d/was"; else mv -n -- "$d/was" "$CHECKOUT/$f"; fi  # file just now
    rmdir "$d" || echo "BOTH KEPT: $f and $a" >&2
  done
  for f; do  # where a file was and the fix has a directory: that directory, once it is empty
    [ ! -d "$CHECKOUT/$f" ] || [ "$(co cat-file -t "$old:$f" 2> /dev/null)" != blob ] ||
      find "$CHECKOUT/$f" -depth -type d -empty -delete
  done; co checkout-index -q -- "$@"; false
}
if owned && on_b && old=$(co rev-parse HEAD) && co diff --quiet --no-ext-diff --no-textconv HEAD -- "$@" &&
  new=$(export GIT_INDEX_FILE="$S/fix.index"; co read-tree "$old" && co apply --cached --whitespace=nowarn "$S/fix.patch" &&
    tree=$(co write-tree) && co commit-tree -p "$old" -F "$S/msg.txt" "$tree") &&
  co apply --check --index --whitespace=nowarn "$S/fix.patch" &&
  { co apply --index --whitespace=nowarn "$S/fix.patch" || put_back "$@"; }
then
  if co update-ref -m "commit: break-test fix" "refs/heads/$B" "$new" "$old"; then echo "committed $new on $B"; ok=1
  else echo "NOT COMMITTED: $B has moved" >&2; ok=; fi
  { [ "$ok" ] && on_b; } || co diff --quiet --cached --no-ext-diff HEAD -- "$@" ||
    { co apply -R --index "$S/fix.patch" && echo "TAKEN BACK from the files: another branch is out, or $B has moved" >&2 ||
      echo "NOT TAKEN BACK: another branch is out, or $B has moved, and the fix is in the files: git status" >&2; }
  [ "$ok" ]
else echo "NOT APPLIED: not your checkout, not on $B, or one of these files is changed or cannot be written:" >&2
  co --no-optional-locks status --short -- "$@" >&2; false; fi
```

Commit the fix in the clone too, so that the next patch holds the next fix alone: `git -C "$S/probe/clone" -c
core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=probe -c user.email=probe@localhost commit -q -F "$S/msg.txt"`. To undo a fix,
make its reverse the patch, `git -C "$CHECKOUT" diff-tree -p -R --binary --no-ext-diff COMMIT^ COMMIT > "$S/fix.patch"`,
with its files in the `set` line and a message of its own, and run the second block again; undo it in the clone too,
with `git -C "$S/probe/clone" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=probe -c user.email=probe@localhost revert
--no-edit` of its commit there, so that the next fix is verified on what the branch has. Say in the report that the
user's hooks did not run on these commits, and that they are not signed.

Never run `git checkout -- <file>`, `stash`, `reset` or `clean` with the checkout as the working directory during the run. In the first run, one such command aimed at a clone ran in the checkout and reverted an uncommitted fix; it was restored from the clone's verified copy.

## Pinning the commit under test

Every step that matters is guarded with its own `|| exit`, because `set -e` is switched off inside a subshell that its
caller tests (`if ( ... )`, `( ... ) || handler`). Git's location overrides are cleared and the clone's top level is
checked, so a failed step or an inherited `GIT_DIR` never sends git to the user's checkout. Each API answer is captured
by a checked command substitution and must be a commit id, and the provenance file exists, marked UNVERIFIED, before
anything is fetched, so an interrupted run leaves that status:

```bash
(
  set -euo pipefail
  unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR
  S=$(mktemp -d /var/tmp/bt.XXXXXX) || exit 2                       # fresh: no leftover clone is reused;
  # short, wherever TMPDIR is; layout.sh, written after this, gets it as its S
  echo "work directory: $S" >&2
  sha() { [[ $1 =~ ^[0-9a-f]{40}$ ]]; }
  # head and base from one response, so they describe one state of the pull request; read, never typed
  PR=$(gh api repos/OWNER/REPO/pulls/N --jq '"\(.head.sha) \(.base.sha)"') || exit 2
  read -r HEAD_SHA BASE_SHA <<<"$PR" || exit 2
  { sha "$HEAD_SHA" && sha "$BASE_SHA"; } || exit 2
  status() { printf 'head %s\nbase %s\nstatus %s\n' "$HEAD_SHA" "$BASE_SHA" "$1" > "$S/provenance.tmp" \
    && mv -f "$S/provenance.tmp" "$S/provenance.txt"; }               # replaced whole, never left half-written
  status "UNVERIFIED: the run has not ended" || exit 2
  mkdir -p "$S/git-template/hooks" "$S/git-template/info" || exit 2  # not the user's git template, as in mkclone
  git clone -q --origin origin --template="$S/git-template" https://github.com/OWNER/REPO "$S/clone" || exit 2
  cd "$S/clone" || exit 2
  [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || exit 2    # git works in this clone and nowhere else
  git fetch -q origin "refs/pull/N/head" || exit 2                   # works for a pull request from a fork too
  FETCHED=$(git rev-parse FETCH_HEAD) || exit 2
  [ "$FETCHED" = "$HEAD_SHA" ] || { status "VOID: the fetched head is $FETCHED" || exit 2; exit 1; }
  git checkout -q --detach "$HEAD_SHA" || exit 2
  [ "$(git rev-parse HEAD)" = "$HEAD_SHA" ] || exit 2
  # ... the baseline and the probes; each retained fix is recorded with its own commit, apart from the head ...
  END=$(gh api repos/OWNER/REPO/pulls/N --jq .head.sha) && sha "$END" \
    || { status "UNVERIFIED: the head could not be read again" || exit 2; exit 3; }
  [ "$END" = "$HEAD_SHA" ] || { status "VOID: the head moved to $END" || exit 2; exit 1; }
  status "VERIFIED: the head is still $END" || exit 2
)
```

The file keeps the head and base read at the start beside the status, and a VOID status names the commit seen instead.
Exit 2 means the run could not set up or record its status; a provenance file, if one was written, still says
UNVERIFIED.
A result is for the recorded head, not for a later one, and not for the head's merge with a base that moved since.
For a branch without a pull request, read the head at both ends with `git ls-remote https://github.com/OWNER/REPO
refs/heads/BRANCH`: a `git fetch` in a clone that `mkclone` made reads the checkout's copy of the branch, not the
host's. Where the checkout's branch has commits that the host's lacks, or there is no host, ask the user which head is
meant, and without an answer test the checkout's: read it with `git -C "$CHECKOUT" rev-parse refs/heads/BRANCH` at both
ends, and say in the report that the host does not have it. Where the run's own fixes went on that branch, the end is
VERIFIED when `git -C "$CHECKOUT" log --format=%H HEAD_SHA..BRANCH` lists the recorded fix commits and nothing else, and
`git -C "$CHECKOUT" merge-base --is-ancestor HEAD_SHA BRANCH` holds: a branch that was set back has lost that head.

## Platforms CI runs and you cannot: removing the session's APIs

Python runs the `import` lines of every `.pth` file in a site-packages directory at start-up, so the shim goes into a
virtual environment made for the probe: a module in its site-packages and a `.pth` file that imports it. Run the tests
with the venv's interpreter. A test that starts Python by `sys.executable` then starts the venv's interpreter too, and
the shim loads there even under `-I`, `-E` or `-s` or with a cleaned environment: those skip environment variables and
the user's site directory, not the venv's own site-packages. It does not load under `-S`, nor in a process started
through another interpreter path (`python3` from `PATH`, a hard-coded path); a role for such a process shows it missing.
A `PYTHONPATH` directory misses every `-E`, `-I` and cleaned-environment start. A `sitecustomize.py` in the venv is
shadowed when the interpreter's standard library has one of its own, as some distributions and containers do (check
with `python3 -c "import sitecustomize; print(sitecustomize.__file__)"`); the `.pth` file is not. The shim finds its log
through `SHIM_LOG`, or through a `LOGPATH` file in the venv when a test cleared the environment. If neither exists, the
start prints `Error processing line 1 of .../_bt_shim.pth` and a traceback on its standard error, goes on without the
shim's log line, and the check below fails. Read the run's standard error before reporting a role as missing: that
error means the process started and the shim failed in it; no error and no line means no such process started, or it
did not start through the venv's interpreter. Each process that loads
the shim writes one line, with the arguments it was started with (`sys.orig_argv`):

```python
# $S/no_waitid.py: the process APIs Python on macOS lacks (installed into the venv as _bt_shim.py). From 3.13 on it has
# os.waitid there: take (os, "waitid") out of REMOVE for a project that needs 3.13 or later
import json, os, signal, sys
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for module, name in REMOVE:
    if hasattr(module, name):
        delattr(module, name)
with open(os.environ.get("SHIM_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip(), "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", None), "file": __file__,
                        "still_present": [n for m, n in REMOVE if hasattr(m, n)]}) + "\n")
```

```sh
# shim_venv NAME FILE: a venv of the gate's interpreter whose every start loads FILE. --system-site-packages keeps
# what the tests import (pytest, the project's dependencies) visible; the venv itself is under $S. Make it again, with the
# clone's own python3, in each clone that a test is run in: it sees the packages, and the code, of the clone it was made in
shim_venv() {
  python3 -m venv --clear --without-pip --system-site-packages "$S/venv-$1" || return 1
  SP=$("$S/venv-$1/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))') || return 1
  { echo 'import _bt_shim'; python3 -I -c 'import site, sys  # where python3 is a venv itself: what it has, .pth files too
for d in site.getsitepackages() if sys.prefix != sys.base_prefix else ():
    print(f"import site; site.addsitedir({d!r})")'; } > "$SP/_bt_shim.pth" || return 1
  cp "$2" "$SP/_bt_shim.py" && echo "$SP/_bt_shim.py"
}
```

A process that skips the shim writes nothing, so the log cannot show what it missed: the probe covers the processes the
log lists and no others. Name the processes the probe needs as roles (the test runner, and each process that runs the
code under study, however the tests start them: directly or through `npm test` or `make`). A role names arguments by
position in `sys.orig_argv` (Python 3.10 or later; on an older Python the line has no arguments and the check fails),
each a regular expression the whole argument must match, and how many starts it needs; a start counts for a role only
if it fits no other role, so one process cannot stand for two. `python -m pytest` is `["python", "-m", "pytest",
...]`; a console script such as `pytest` is `["/path/to/python3", "/path/to/pytest", ...]`, so its role names position
1 as `.*/pytest`. The check prints every start listed and fails
if a role lacks starts of its own, or any start kept an API or came from another file:

```bash
ROLES='{"runner": {"argv": {"1": "-m", "2": "pytest"}}, "worker": {"argv": {"2": ".*/worker[.]py"}, "count": 1}}'
SHIM=$(shim_venv no_waitid "$S/no_waitid.py")                  # each time, in the clone the test runs in
if fresh && D=$(mktemp -d "$S/shim.XXXXXX"); then              # a fresh directory: no earlier evidence in it
  echo "$D/shim.log" > "$S/venv-no_waitid/LOGPATH"             # for a start whose environment was cleared
  RESULT=0
  SHIM_LOG="$D/shim.log" "$S/venv-no_waitid/bin/python" -m pytest tests/test_process_supervisor.py || RESULT=$?
  CHECK=0; python3 -I "$S/startup_check.py" "$D/shim.log" "$SHIM" "$ROLES" || CHECK=$?
  [ "$CHECK" = 0 ] && echo "the shim took effect in the starts listed (no others are known to); tests exit $RESULT" \
    || echo "NOT PERFORMED: a role has no start of its own, or a start kept an API (the tests' result says nothing)"
else
  echo "NOT PERFORMED: not in a clone of this run, or no fresh directory"
fi
```

```python
# $S/startup_check.py LOG FILE ROLES: checks the start lines that FILE, the shim, wrote to LOG. ROLES is JSON,
# {"name": {"argv": {"index": "regex"}, "count": n}}: a start fits a role when each regex fullmatches the argument at
# its index, and counts for it only if it fits no other role. Exit 0 if every start came from FILE with its arguments
# and no API left, no line was reported lost, and each role has `count` (default 1) starts of its own
import json, os, re, sys
log, file, roles = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
rows = [json.loads(line) for line in open(log)] if os.path.exists(log) else []
starts = [r for r in rows if "file" in r]
def fits(r, role):
    a = r["argv"] or []
    return all(int(i) < len(a) and re.fullmatch(x, a[int(i)]) for i, x in role["argv"].items())
bad = [r for r in starts if os.path.realpath(r["file"]) != os.path.realpath(file) or r["still_present"] or not r["argv"]]
short = []
for name, role in roles.items():
    own = [r for r in starts if fits(r, role) and not any(fits(r, o) for n, o in roles.items() if n != name)]
    if len(own) < role.get("count", 1):
        short.append(f"{name} ({len(own)} of {role.get('count', 1)})")
for r in starts:
    print("start:", r["pid"], json.dumps(r["argv"])[:110], "NOT VALID" if r in bad else "")
lost = os.path.exists(log + ".incomplete")
print("roles without starts of their own:", ", ".join(short) or "none", "| a line reported lost:", "yes" if lost else "no")
sys.exit(0 if starts and roles and not bad and not short and not lost else 1)
```
Each line is one interpreter start: a process that replaces itself (`os.execv`) adds a line only if the new interpreter
loads the shim, and its line carries the new arguments. Before the probe, read how the tests start Python (`subprocess`
calls with `-S`, an interpreter other than `sys.executable`, `env=` or a cleaned environment) and give each process
that runs the code under study a role; one that cannot load the shim makes the probe not performed for that code. An exec trace
(`strace -f -e trace=execve,execveat`) can list Python processes the log lacks, but tracing changes timing and how
processes are observed, so it is a separate run whose list goes in the report, never the run whose result is read. A
pass says nothing about code that ran in a process the log does not list.
Choose the APIs from the code's own platform branches (`grep -rn "hasattr(os\|sys.platform\|except AttributeError"`),
and remove one at a time where the branches allow it. The neutral control keeps the start-up change and removes
nothing: the same file with `REMOVE = ()`, in a venv of its own (`shim_venv neutral "$S/neutral.py"`), run and checked
the same way. A
failure with the API shim that passes with the neutral one is the removal's doing; it is a finding only when its
traceback, a log line or coverage shows it in a listed process, on a path the platform without these APIs takes (a test
or branch that runs only where the APIs exist fails for the probe's reason: a probe defect). A failure with both belongs
to the start-up change or to the project without the shim. This runs one platform's fallback path on another platform;
it is not a run on that platform.

## Signal targets in process-supervision code

The defect this looks for is a signal to an id whose owner is gone; sending it could reach an unrelated process of the
user's (a git clone does not isolate processes). So the recipe records the targets and sends nothing. It is installed
like the shim above (`shim_venv recorder "$S/recorder.py"`, which reaches `-I` and `-E -s` starts), in a test harness
whose every signalling call goes through the wrapped functions, or the probe is not performed: read the code first,
because a function reference taken before the wrapper was loaded, a child that does not load it, native code or another
program can still send. A nonzero signal is not sent and the call returns as if it had succeeded, even for a pid that no
longer exists: the record shows what was targeted and when, and nothing about how the code behaves after a real signal
or a real error. Code that then waits for the process to end can wait for ever, and what it meant to end goes on: so the
run has a time limit, in a containment (SKILL.md, section 2). A run that the limit cut short is not rerun from the
start, where it would wait again: its record is read for the tests it reached, and each test after the one that waited
is run alone, or is NOT PROBED. Behaviour under real signals is checked only inside an isolation that already exists and
is verified for the purpose (a disposable virtual machine or container whose only workload is the run), never by making
this recorder send.

Signal 0 sends nothing (it asks whether the process exists), so it goes to the real function and the code sees the true
answer. The recorder converts the target and the signal to integers once and passes on only those integers; a call
whose target or signal is not an integer gets the conversion's `TypeError`, and the real function is not called. Each
line has the call's outcome: `returned` (signal 0 answered), the exception's name, or `not sent`. A line the recorder
cannot write in full is reported, separately, in a `.incomplete` file beside the log and on standard error. No report
does not prove the record complete (a test runner can hide standard error), so a conclusion covers the calls recorded.
Each interpreter start writes a start line once its wrappers are in place, and roles name the starts that must have
one. Each line also records what the kernel showed immediately before the intercepted call. These observations are
taken before the call, not at a delivery, since no nonzero signal is delivered:
- For a positive pid passed to `kill`, `child_state` comes from `waitid` with `WEXITED | WNOHANG | WNOWAIT`, which
  reaps nothing. It is one of:
  - `child-exited`: an exit is waiting to be reaped, so the id is still held;
  - `child-no-exit-seen`: the target is the sender's child and has no exit to report (running or stopped);
  - `not-our-child`: never the sender's child, or already reaped.
- For a process group, `group_members` lists the processes this `/proc` shows in that group, each as
  `[pid, parent pid, state]`; it is `null` where there is no `/proc`. Next to it, `leader_child_state` is the `waitid`
  answer for the process whose pid equals the group id. It concerns that one process as the sender's child and says
  nothing about the group's other members.
- `target_kind` names what the call means, because the target number alone does not say:
  - `pid`: `kill` with a positive target;
  - `group`: `killpg` with an id above 1, or `kill` with a negative target below -1. `group` is the id;
  - `own-group`: `kill(0, ...)` or `killpg(0, ...)`, the sender's own group, resolved to `os.getpgrp()` at the call;
  - `broadcast`: `kill(-1, ...)`, or `killpg(1, ...)`, which libc turns into `kill(-1, ...)`: every process the sender
    may signal. It is not a group, and nothing is scanned for it;
  - for a negative id to `killpg`, what this libc does with one, found when the recorder loads (`NEGATIVE_KILLPG`, also
    in each start line): the real `killpg(-own pid, 0)` is called once before any wrapper is in place, and signal 0
    delivers nothing. EINVAL gives `invalid`, since the libc refuses it before sending (glibc 2.39 did:
    `os.killpg(-pid, 0)` raised errno 22). A return gives `pid`, since the libc passes the id through to `kill`, which
    then names a single process; `group` is not set, and `child_state` is recorded for that pid. Any other answer
    gives `unresolved`, which is read as possibly a pid.

Read first any `broadcast` call from the code under study, a nonzero signal to a pid that was `not-our-child`, or a
nonzero signal to a group whose `group_members` was empty. The
recorder answered as if such a call had succeeded, so check the code did not take that as evidence. Also read a group
whose members are none of the sender's own processes: the id named another group at that moment. A `/proc` scan is a
snapshot of the sender's pid namespace and can miss a process that is starting or ending.

It also records the four innermost callers (`file:line`), so lines from the code under study can be told from the
tests' own. A child forked without exec inherits the wrappers and records its calls under its own pid, without a start line
of its own: it is covered when its parent's start is listed.

```python
# $S/recorder.py: installed into a venv as _bt_shim.py (shim_venv); records, never sends a nonzero signal
import errno, json, operator, os, signal, sys, time
LOG = os.environ.get("SIGNAL_LOG") or open(os.path.join(sys.prefix, "LOGPATH")).read().strip()
_fstat, _open, _write, _close, _getpid, _time = os.fstat, os.open, os.write, os.close, os.getpid, time.time  # kept: a test
# can put a stand-in in the place of any of them while the code signals
try:
    _fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)    # one write per line
    _id = _fstat(_fd)[1:3]
except OSError:
    _fd = _id = None                   # every line is then reported lost; the wrappers are installed all the same
def _logfd():                          # code that closes every descriptor can have given that number to a file of its own
    global _fd
    try:
        if _fstat(_fd)[1:3] == _id:
            return _fd
    except (OSError, TypeError):
        pass
    fd = _open(LOG, os.O_WRONLY | os.O_APPEND)
    if _fstat(fd)[1:3] != _id:
        _close(fd)
        raise OSError("the log is another file now")
    _fd = fd
    return fd
_waitid = getattr(os, "waitid", None)  # taken before any shim removes it
def _negative_killpg():                # what this libc does with killpg(-id): found once, before any wrapper
    try:
        os.killpg(-os.getpid(), 0)     # signal 0 delivers nothing; a pass-through libc makes it kill(own pid, 0)
        return "pid"
    except OSError as e:
        return "invalid" if e.errno == errno.EINVAL else "unresolved"
NEGATIVE_KILLPG = _negative_killpg()
def _log(row):                         # never raises and holds no lock: a lost line is reported, not passed on
    try:
        line = (json.dumps({"pid": _getpid(), **row}) + "\n").encode()
        if _write(_logfd(), line) == len(line):
            return
        problem = "a short write"
    except Exception as e:
        problem = repr(e)
    try:
        _close(_open(LOG + ".incomplete", os.O_WRONLY | os.O_CREAT, 0o644))
    except Exception:
        pass
    try:
        _write(2, f"signal recorder: a line was lost ({problem})\n".encode())
    except Exception:
        pass
def _child_state(pid):                 # one pid, as the sender's child, without reaping; None where waitid is missing
    if _waitid is None or pid <= 0:
        return None
    try:
        info = _waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return "child-exited" if info else "child-no-exit-seen"
    except ChildProcessError:
        return "not-our-child"
    except Exception as e:
        return type(e).__name__
def _target_kind(mechanism, target):  # what kill/killpg's target means, and the group id it names, if any
    if mechanism == "kill":
        if target > 0:
            return "pid", None
        if target == 0:
            return "own-group", os.getpgrp()
        if target == -1:
            return "broadcast", None
        return "group", -target
    if target == 1:                                                      # killpg: libc calls kill(-target)
        return "broadcast", None
    if target > 1:
        return "group", target
    if target == 0:
        return "own-group", os.getpgrp()
    return NEGATIVE_KILLPG, None                                         # invalid, pid or unresolved (this libc)
def _group_members(pgid):              # processes this /proc shows in group pgid; None without /proc
    if not os.path.isdir("/proc/self"):
        return None
    rows = []
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open(f"/proc/{name}/stat", "rb") as f:
                    fields = f.read().rsplit(b")", 1)[1].split()     # state, ppid, pgrp, ...
            except OSError:
                continue                                              # ended during the scan
            if int(fields[2]) == pgid:
                rows.append([int(name), int(fields[1]), fields[0].decode()])
    return rows
def _wrap(real, mechanism):
    def call(target, sig, *rest, **kw):
        row = {"t": _time(), "mechanism": mechanism, "target": None, "signal": None, "outcome": "not sent"}
        f, where = sys._getframe(1), []
        while f is not None and len(where) < 4:
            where.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}"); f = f.f_back
        row["caller"] = where
        try:
            target, sig = operator.index(target), operator.index(sig)   # once: only these integers are passed on
            row.update(target=target, signal=sig)
            if mechanism != "pidfd":                                     # a pidfd target is a descriptor
                kind, group = _target_kind(mechanism, target)
                row["target_kind"] = kind
                if kind in ("pid", "unresolved"):                          # one process, or possibly one
                    row["child_state"] = _child_state(abs(target))
                elif group is not None:                                  # group or own-group
                    row.update(group=group, group_members=_group_members(group),
                               leader_child_state=_child_state(group))
            if sig == 0:                                                 # asks whether the target exists
                result = real(target, 0, *rest, **kw)
                row["outcome"] = "returned"
                return result
        except BaseException as e:
            row["outcome"] = type(e).__name__
            raise
        finally:
            _log(row)
    return call
os.kill = _wrap(os.kill, "kill")
if hasattr(os, "killpg"):
    os.killpg = _wrap(os.killpg, "killpg")
if hasattr(signal, "pidfd_send_signal"):
    signal.pidfd_send_signal = _wrap(signal.pidfd_send_signal, "pidfd")
_log({"argv": getattr(sys, "orig_argv", None), "file": __file__, "still_present": [],
      "negative_killpg": NEGATIVE_KILLPG})
```

To record and remove APIs in one run, append the platform shim's `REMOVE` loop to a copy of this file, after the
wrappers, and change its start line to list what is still present.

```bash
RUN=baseline    # a new name for each invocation: the baseline, the repro, each control, the run after a fix
ROLES='{"runner": {"argv": {"1": "-m", "2": "pytest"}}}'        # every interpreter start that must record
REC=$(shim_venv recorder "$S/recorder.py")                     # each time, in the clone the test runs in
if fresh && D=$(mktemp -d "$S/$RUN.XXXXXX"); then              # a fresh directory: no earlier evidence in it
  echo "$D/signals" > "$S/venv-recorder/LOGPATH"                # for a start whose environment was cleared
  RESULT=0
  SIGNAL_LOG="$D/signals" timeout -k 10 600 "$S/venv-recorder/bin/python" -m pytest tests/test_process_supervisor.py || RESULT=$?
  CHECK=0; python3 -I "$S/startup_check.py" "$D/signals" "$REC" "$ROLES" || CHECK=$?
  [ "$CHECK" = 0 ] && echo "$RUN: recorded in $D/signals for the starts listed; tests exit $RESULT" \
    || echo "$RUN: NOT PERFORMED (a role without the recorder, or a line reported lost)"
  case $RESULT in 124 | 137) echo "$RUN: CUT SHORT by the time limit or a kill (pytest's own exits are single digits): the tests after that one did not run" ;; esac
else
  echo "$RUN: NOT PERFORMED (not in a clone of this run, or no fresh directory)"
fi
```

Then compare each recorded target with what the code could know at that moment. A pid it has already reaped is a
finding. So is a process group id used after the group may have emptied, that is, with its leader reaped and no
member checked for. A
group whose leader was reaped but which still has a member is not one: its id is not reused while a member remains.
These checks are for pid and process group targets. A pidfd target is a descriptor bound to the process it was opened
for: a signal through it cannot reach a process that later takes the same id, so its records are not read for id reuse.
Say which interfaces were wrapped and which starts were listed.

## Contract probes

Section 3A of SKILL.md. Each recipe here was run as written in a Linux container (Python 3.13, a throwaway project), as
a smoke test: on 2026-12-03, and those added on 2026-12-07 and 2026-12-20 on those days. Several were changed in review
after that: the hand-off, the `prctl` shim, `errno0`, the unprivileged run, `compare_runs.py` and `hide.sh`. Their
present text was run as written on 2026-12-23 (the hand-off's, again changed, on 2026-12-24), by the gate script of
StepenkoAnatoli/SkillsMDs pull request #8.

**The reviewer's hand-off.** Snapshot the commit under test from its files alone: `git archive` writes the tree without
the history, so later commit messages (which can name the very defects the review should find) do not come along.

```sh
set -- .  # then one ':(exclude)DIR' for each directory that keeps counterexamples, earlier break-test reports or their Fetchproof projects:
# set -- . ':(exclude)research/break-tests'
C=$S/clone; [ -d "$C" ] || C=$CHECKOUT  # the host's clone of the pinning recipe, else the checkout: it is only read
: "${BASE_SHA:=$(sed -n 's/^base //p' "$S/provenance.txt")}"  # the pinned base; where none was pinned, set BASE_SHA first
git -c core.hooksPath=/dev/null clone -q --bare --template= --no-hardlinks "$C" "$S/review.git" &&  # a copy of its own, for
  mkdir -p "$S/review.git/info" &&  # attributes that give every file, and as committed: export-subst writes commit titles
  echo '* -export-ignore -export-subst' >> "$S/review.git/info/attributes" &&
  mkdir "$S/review" && git --git-dir="$S/review.git" archive --format=tar -o "$S/review.tar" "$HEAD_SHA" "$@" &&
  env -u TAR_OPTIONS tar -xf "$S/review.tar" -C "$S/review" &&
  from=$(git -C "$C" merge-base "$BASE_SHA" "$HEAD_SHA") &&  # not the base itself: what it gained since is not the change's
  git -C "$C" diff --no-ext-diff --no-textconv --no-color "$from" "$HEAD_SHA" -- "$@" > "$S/review.diff" && [ -s "$S/review.diff" ] ||  # empty: the base is the head, or the change is left out
  { echo "NO HAND-OFF: the snapshot or the diff is incomplete, or the diff is empty" >&2; false; }
```

A tree that keeps the earlier runs' counterexamples names every earlier defect in their inventory, and a reviewer who
reads it is no longer fresh. Tell the reviewer which directories were left out.

`git archive` honours the `export-ignore` and `export-subst` attributes, which the copy's own `info/attributes` turns
off (the clone, where the gate runs, keeps the project's); still check that the snapshot holds every changed file and
its callers (compare `git --git-dir="$S/review.git" ls-tree -r --name-only "$HEAD_SHA"` with it, the excluded directories apart) before the handoff.
Brief the reviewer with the paths of these two, the section 3A text, and the gate's commands; nothing from the pull
request's conversation or earlier reviews. Ask for one record per hypothesis, in `$S/hypotheses.md`:

```text
H3  tools/cache.py:88  claim: "an entry is removed only while nobody holds it"
    failure: check then act. entry_unused() at :84 and os.remove at :88 are separate; another thread can pin the
    entry between them.
    preconditions: the entry unused at :84, pinned before :88
    counterexample: force the pin between the two lines; observe whether the file is removed while pinned
    correct: no removal of a pinned entry
    seam: patch cache.entry_unused to pause after its answer; record cache.os.remove
    external facts: none
    safe to run: yes, in the scratch directory
```

The record is an illustration of the shape, not a claim about any project. Results go beside each record only once its
probe has run. The reviewer also lists, one line each, the claims it examined and cleared without a hypothesis.

**An injected error or state, where the code looks it up.** Patch the name the code under test reads: for `import os`
and `os.remove(...)` that is the attribute of the `os` module; for `from os import remove` it is `cache.remove`.
Patching another binding leaves the code calling the real function.

```python
import errno, multiprocessing, os, threading, unittest
from unittest import mock
import cache                                          # the module under test

def pin_during_eviction(conn, at):
    """Runs in a child process. The eviction is paused after its check, or at its removal (a lock given back between the two
    lets a pin in there alone); a pin is made, then the eviction is released. The child sends what happened and ends itself inside the patches, so no thread of it ever runs unpatched."""
    checked, go, settled, pinned = (threading.Event() for _ in range(4))
    events, errors, setup = [], [], None
    real_check, real_pin = cache.entry_unused, cache.pin
    real_lock = getattr(cache, "_lock", None)    # the lock the code may hold across check and act, if any
    class SeenLock:                               # tells the test when the pin finds that lock taken
        def __enter__(self):
            if real_lock is not None and not real_lock.acquire(blocking=False):
                if threading.current_thread().name == "pin":
                    events.append("pin blocked"); settled.set()
                real_lock.acquire()
            return self
        def __exit__(self, *exc):
            if real_lock is not None:
                real_lock.release()
            if "pin blocked" in events and threading.current_thread().name != "pin":
                pinned.wait(2)                    # the pin that waits for it comes next, not this thread again
    def pause(here):
        if here == at:
            checked.set()
            if not go.wait(5):
                raise TimeoutError("the test never released the action")
    def check(*a):
        ok = real_check(*a); pause("check")
        return ok
    def remove(path):
        pause("removal"); events.append("removed")
    def pin(key):
        real_pin(key); events.append("pinned"); settled.set(); pinned.set()
    def run(fn, *args):                           # a thread's exception is kept for the test, not only printed
        try:
            fn(*args)
        except BaseException as e:
            errors.append(repr(e))
    t = threading.Thread(target=run, args=(cache.evict, "k"))
    r = threading.Thread(target=run, args=(pin, "k"), name="pin")
    with mock.patch.object(cache, "entry_unused", check), \
         mock.patch.object(cache, "_lock", SeenLock(), create=True), \
         mock.patch.object(cache.os, "remove", remove):
        try:
            t.start()
            if not checked.wait(5):
                setup = "the eviction never reached its " + at
            else:
                r.start()
                # Release the action only once the pin has either finished or found the lock taken. Both are events
                # the code's own path sets, so a pin thread that has not run yet cannot make the test pass.
                if not settled.wait(5):
                    setup = "the pin neither finished nor blocked: the interleaving was not set up"
        finally:
            go.set()
            for th in (t, r):
                if th.is_alive():
                    th.join(5)
            conn.send({"events": events, "errors": errors, "setup": setup,
                       "alive": [th.name for th in (t, r) if th.is_alive()]})
            os._exit(0)                           # still inside the patches: a thread left running ends with us

class Contract(unittest.TestCase):
    def test_refused_read_is_raised_not_reported_missing(self):   # failure 5: an error code given one meaning
        # The contract under test: only a missing entry is "missing"; a refusal is raised to the caller.
        refused = PermissionError(errno.EACCES, "injected refusal")
        with mock.patch.object(cache, "_read", side_effect=refused):
            with self.assertRaises(PermissionError):
                cache.lookup("k")

    def test_no_removal_after_the_entry_is_pinned(self):    # failure 2: the interleaving is established, not hoped for
        for at in ("check", "removal"):
            with self.subTest(paused_at=at):
                ctx = multiprocessing.get_context("fork")  # the child starts from this process, which has no other thread
                recv, send = ctx.Pipe(duplex=False)
                child = ctx.Process(target=pin_during_eviction, args=(send, at))
                child.start()
                try:
                    self.assertTrue(recv.poll(30), "the scenario did not report")
                    got = recv.recv()
                finally:
                    child.kill(); child.join()            # whatever still runs in it ends now, never unpatched
                self.assertIsNone(got["setup"], got["setup"])
                self.assertEqual(got["alive"], [], "a thread did not finish")
                self.assertEqual(got["errors"], [], "a thread raised")
                events = got["events"]
                self.assertIn("pinned", events, "the pin never happened")
                if at == "removal" or "removed" in events:  # code that checks again under its lock sees a pin made after the check
                    self.assertIn("removed", events, "the eviction under test never removed anything")
                    self.assertLess(events.index("removed"), events.index("pinned"), "removed after the entry was pinned")
```

The seam is the lock: a test that cannot see the lock the code uses has no event for "blocked", and must say the
interleaving was not established rather than pass. The eviction is stopped twice, in a run each: after its check, and at
its removal. The first shows a pin that comes between the two, where the lock is given back there too; the second, a removal that holds
no lock. The test
passes only when both threads finished without an exception, the removal happened when it was stopped there, and it never
came after the pin; a probe whose operation never ran cannot pass.
The scenario runs in a forked child process, which sends its result and ends with `os._exit` while still inside the
patches. A thread that outlives its bounded join therefore never runs against the restored functions: it ends with the
child. The parent kills the child in a `finally`, also when it never reports. When a setup step fails, the child
reports which one, after releasing the eviction and joining. The fork is made while the test process has no other
thread, so the child starts from a consistent state. The neutral control is the same test with the injection removed
(a `FileNotFoundError` in place of the refusal, with `"missing"` expected; the pin left out, with the wait on `settled`
dropped): it must pass, or the failure belongs to the harness. Record the patched symbol, what it raised or returned, the call
order, and whether the real API was reached. An injected errno shows which branch the code takes for it, not what a
kernel returns: that is an external fact.

**Real id reuse, in a disposable PID namespace.** Never on the host: a reused id there belongs to someone else's
process. Inside a new PID namespace the run is pid 1, ids are allocated from 2 upward, and writing
`/proc/sys/kernel/ns_last_pid` makes the next fork take a chosen id. A reaped group's id can then be handed to a
harmless replacement on purpose, and the reuse checked before any action.

The replacement is the observer. It blocks every catchable signal before it says it is ready, so any signal that
reaches it stays pending rather than being handled at some later moment. Before the code under test runs, the harness
checks the observation: it sends a marker (SIGWINCH) through the replacement's own pidfd, the replacement takes the
marker off its pending set (`sigwait`) and reports a set that must then be empty. After the code under test returns,
the replacement reports its pending set (`sigpending`) again, and that set is what the code sent. Signals are sent
synchronously, and blocked ones stay pending until read, so nothing the code sent before returning can arrive after
the report. Since the marker was taken off before the code ran, a marker signal the code sends itself is still seen:
standard signals do not queue, so a marker left pending would have hidden one. SIGKILL and SIGSTOP cannot be
blocked: a replacement that is killed is reported as `killed`, one that is stopped gives no report (exit 4). The harness also shows the pidfd case: a pidfd opened before the reap
stays bound to the original, and one opened by the old pid after the reuse binds to the replacement.

```python
# $S/reuse.py MODE: run as pid 1 of a fresh PID namespace (below). MODE "reuse" hands a reaped group's id to a
# harmless replacement; "control" gives the replacement another id. The code under test then acts on the old id.
# Exit 0: nothing reached the replacement. 1: something did. 3: the case was not set up. 4: the probe failed.
# 5: nothing did, but the code raised what no system call does: its own refusal, or a slip in how it was called. Read which.
import os, select, signal, sys, time
sys.excepthook = lambda *e: (sys.__excepthook__(*e), sys.stdout.flush(), os._exit(4))  # Python's own 1 is a result here

def act_on_stale_id(old_id, handle):
    """Replace with the call into the code under test, made the way the code really makes it. `old_id` is the id as
    the code holds it after the reap; `handle` is a pidfd taken before the reap. Give the code `handle` only where the
    code itself took its handle before the reap, at that point in its own sequence; never let the harness open a
    handle by `old_id` on the code's behalf. Return only once the code has finished sending."""
    os.killpg(old_id, signal.SIGTERM)                  # this stand-in has the defect's shape: a reaped group's id

CATCHABLE = set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP}
MARKER = signal.SIGWINCH

def leader(observe):
    """A group leader. With observe, it blocks every catchable signal before it is ready. On "C" it takes the marker
    off its pending set (sigwait) and writes what is still pending; on "G" it writes its pending set."""
    ready_r, ready_w = os.pipe()
    go_r, go_w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(ready_r); os.close(go_w); os.setpgid(0, 0)
        if observe:
            signal.pthread_sigmask(signal.SIG_BLOCK, CATCHABLE)
        os.write(ready_w, b"R")
        while observe:
            word = os.read(go_r, 1)
            if word == b"C":
                signal.sigwait({MARKER})               # the marker, taken off: it reached a blocked observer
            elif word != b"G":
                break
            pending = ",".join(str(int(n)) for n in sorted(signal.sigpending()))
            os.write(ready_w, (pending + "\n").encode())
        while True:
            time.sleep(60)
    os.close(ready_w); os.close(go_r)
    try:
        os.setpgid(pid, pid)                           # set from both sides: no race with the child's own call
    except OSError:
        pass
    if os.read(ready_r, 1) != b"R":
        sys.exit(4)
    return pid, ready_r, go_w

def ask(w, r, word):
    """Sends a word to the observer and returns the pending set it reports, or "killed"."""
    try:
        os.write(w, word)
    except BrokenPipeError:
        return "killed"
    line = b""
    while not line.endswith(b"\n"):
        if not select.select([r], [], [], 5)[0]:
            sys.exit(4)                                # no report in 5 s: the probe failed, not a result
        chunk = os.read(r, 256)
        if not chunk:
            return "killed"
        line += chunk
    return [int(n) for n in line.decode().strip().split(",") if n]

def check_observer(own_pidfd, r, w):
    """Before the code runs: the marker reaches the blocked observer, is taken off, and nothing else is pending."""
    try:
        signal.pidfd_send_signal(own_pidfd, MARKER)
    except ProcessLookupError:
        print("the observer died before the code under test ran")
        sys.exit(4)                                    # a probe failure: nothing has been tested
    found = ask(w, r, b"C")
    if found == "killed":
        print("the observer died before the code under test ran")
        sys.exit(4)
    if found != []:
        print("the observer had signals pending before the code under test ran:", found)
        sys.exit(4)                                    # the observation does not work as described: the probe failed

def bound_to(pidfd):
    try:
        signal.pidfd_send_signal(pidfd, 0)
        return "a live process"
    except ProcessLookupError:
        return "a process that is gone"

mode = sys.argv[1]
old, _, _ = leader(observe=False)
before = os.pidfd_open(old)                            # a stable handle taken while `old` is still ours
os.kill(old, signal.SIGKILL); os.waitpid(old, 0)       # the original group: gone, reaped
if mode == "reuse":
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(old - 1))                          # the next fork takes `old`
new, r, w = leader(observe=True)
try:
    own = os.pidfd_open(new)
    print("original", old, "replacement", new, "reused:", new == old)
    if (new == old) != (mode == "reuse"):
        sys.exit(3)
    late = bound_to(os.pidfd_open(old)) if mode == "reuse" else "not opened"   # by the old pid, after the reuse
    print("pidfd opened before the reap is bound to:", bound_to(before),
          "| pidfd opened by the old pid after the reuse is bound to:", late)
    check_observer(own, r, w)
    clean = True
    try:
        act_on_stale_id(old, before)
        acted = "returned"
    except BaseException as e:                         # SystemExit too: what counts first is what it sent
        acted, clean = f"{type(e).__name__}: {e}", isinstance(e, OSError)
    got = ask(w, r, b"G")                              # everything the code sent is pending now
    print("the code under test:", acted, "| reached the replacement:", got)
    sys.exit(1 if got != [] else 0 if clean else 5)
finally:
    try:
        os.kill(new, signal.SIGKILL); os.waitpid(new, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
```

```sh
for mode in reuse control; do
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I "$S/reuse.py" "$mode"; echo "$mode rc=$?"
done
```

With the stand-in, `reuse` exits 1 (SIGTERM reached the replacement) and `control` exits 0 (the stale id named no
group). The pidfd opened before the reap is bound to a process that is gone; the one opened by the old pid after the
reuse is bound to a live process, the replacement.

To test real code, replace `act_on_stale_id` with the call into it, keeping the rest. The integration has to keep the
code's own acquisition sequence:
- If the code takes a handle (a pidfd) before the process can be reaped, take `before` at that same point and hand it
  to the code.
- If the code opens its handle from the id later, which is itself the hypothesis being tested, let the code do that
  at the point where it really does.
- Never let the harness open a handle by the old id on the code's behalf: that tests a reconstruction, not the code.

The code must also have finished sending when the call returns. Code that signals from another thread or process
needs a completion event of its own before the harness asks for the pending set. Without user namespaces (`unshare` fails), the case is
NOT PROBED with that reason. Exit 3 means the reuse was not established, and exit 4 means the probe failed; neither is
a pass. Exit 5 is one only where the exception that the line names is the code's own refusal of the stale id.

**An outer policy's answer, at the call (step 2).** A policy outside the process (a container runtime's seccomp
profile, a sandbox's) can answer a call with an errno, or with success without making it. Give that answer where the
code makes the call. In Python, wrap the object the code calls, in a startup shim that acts only in the one process the
hypothesis names, and keep the object's interface: the same object each time, its `argtypes`, `restype` and
`errcheck` the real function's. Match an argument by the value the native function receives, and answer only a call
the wrapper can answer as the policy would, with nothing of the library's own (argument conversion, result
processing) skipped. Refuse any other: a value ctypes would refuse or cut to fit (an int too wide for a C int, a
64-bit c_ulong for an int parameter) can make the native call receive another value than the one compared. For
code that types the function or passes such values, use a real filter (below).
Here `prctl(PR_SET_DUMPABLE, ...)` answers 0 and is not made:

```python
# $S/prctl_shim.py: prctl(PR_SET_DUMPABLE, ...) answers 0 and is not made, in a library loaded through ctypes.CDLL
# after this runs. It answers only a call it can answer as a policy would, with nothing of ctypes' own skipped: the
# documented shape prctl(option, arg2, arg3, arg4, arg5), untyped (no argtypes or errcheck set, restype the default
# c_int), every argument a C int as passed (a Python int in the C int range, or a c_int: those types exactly, not a
# subclass), so the value the native function receives is the value matched. While it is active, a call through a
# typed prctl, a call whose option is passed in any other form, and a matched call in any other shape raise TypeError
# before the real call: the probe then fails instead of misleading. Every other call, and every other name, goes to the
# real function. MATCH = None is its neutral control: every call made, typed or not. Each answer and each refusal is
# appended to the file BT_PRCTL_LOG names, if it names one: a refusal the code under test catches (except Exception)
# still shows there, and so do answers and refusals in other processes the shim acts in.
import ctypes
import os

MATCH = 4  # PR_SET_DUMPABLE
LOG_LOST = 0  # lines BT_PRCTL_LOG did not get: nonzero means the log is not the whole record
_Real = ctypes.CDLL


def _c_int(a):  # the C int a native int parameter receives from A, where that is certain; else None
    if type(a) is ctypes.c_int:  # the exact type: a subclass's value can say another number than ctypes passes
        return a.value
    if type(a) is int and -2 ** 31 <= a < 2 ** 31:
        return a
    return None


_LOG_NAMED = os.environ.get("BT_PRCTL_LOG") or ""
try:  # a relative name anchored where the shim was imported (link/.. left to the kernel); an absolute one as it is
    _LOG_RESOLVED = os.path.join(os.getcwd(), _LOG_NAMED) if _LOG_NAMED and not os.path.isabs(_LOG_NAMED) else ""
except OSError:  # none at import: fixed by the first line that finds a working directory, written or not
    _LOG_RESOLVED = ""


def _record(line):
    global LOG_LOST, _LOG_RESOLVED
    path = os.environ.get("BT_PRCTL_LOG")
    if path:
        try:
            if not os.path.isabs(path) and path == _LOG_NAMED:  # resolved once: the same pathname for the whole process
                _LOG_RESOLVED = _LOG_RESOLVED or os.path.join(os.getcwd(), path)
                path = _LOG_RESOLVED
            elif not os.path.isabs(path):  # a name the code set later: where it is used
                path = os.path.join(os.getcwd(), path)
            with open(path, "a", encoding="utf-8", errors="backslashreplace") as log:  # no locale default: no
                log.write(f"{os.getpid()} {line}\n")                                  # EncodingWarning to raise
        except Exception as error:  # the answer or refusal stands; the log is incomplete: LOG_LOST counts it, and
            LOG_LOST += 1           # stderr says so where it can
            try:  # straight to descriptor 2: a buffered write that failed would fail again at exit (status 120)
                why = getattr(error, "strerror", None) or error
                os.write(2, f"prctl_shim: BT_PRCTL_LOG {path}: {why}: not logged: {line}\n"
                         .encode("utf-8", errors="backslashreplace"))  # a path's non-UTF-8 bytes too
            except Exception:  # the note is best effort: nothing here may replace the answer or the refusal
                pass


def _refuse(why):
    _record("refused: " + why)
    raise TypeError("prctl_shim " + why)


class _Prctl:
    answered = 0

    def __init__(self, real):
        object.__setattr__(self, "_real", real)

    def __call__(self, /, *args, **kwargs):  # keywords too, self=0 among them: ctypes accepts them untyped
        if MATCH is None:
            return self._real(*args, **kwargs)
        real = self._real
        if real.argtypes is not None or real.errcheck is not None or real.restype is not ctypes.c_int:
            _refuse("cannot answer through a typed prctl: ctypes converts the values first")
        option = _c_int(args[0]) if args else None
        if option is None:
            _refuse("cannot tell which option this call passes: pass it as an int in C int range")
        if option != MATCH:
            return real(*args, **kwargs)
        if len(args) != 5 or kwargs or any(_c_int(a) is None for a in args):
            _refuse("answers only prctl(option, arg2, arg3, arg4, arg5), five C ints, as a policy would")
        type(self).answered += 1
        _record(f"answered prctl({MATCH}, ...)")
        return 0

    def __getattr__(self, name):  # argtypes, restype, errcheck: the real function's
        return getattr(self._real, name)

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def __delattr__(self, name):  # del lib.prctl.errcheck: the real function's, back to its default
        delattr(self._real, name)


class _CDLL(_Real):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        try:
            self.prctl = _Prctl(self["prctl"])  # one wrapper, kept: lib.prctl is the same object each time
        except AttributeError:  # a library without prctl is left as it is
            pass


ctypes.CDLL = _CDLL
```

It covers a library loaded through `ctypes.CDLL` after it runs, and `prctl` reached as that library's attribute; not
`lib["prctl"]`, `ctypes.cdll` (whose loader kept the class it was made with), `ctypes.PyDLL`, `ctypes.pythonapi`, a
library loaded before it, or one loaded through a name bound to the class before it ran (`from ctypes import CDLL`). It
replaces the class, so `isinstance(lib, ctypes.CDLL)` is false for a library loaded any of those other ways. Check that
the code's call site is one it covers, and that the answer was given: count the answers (`shim._Prctl.answered`, this
process's, a forked child starting from its parent's count: read a child's answers from the log, by its pid, the pid as
the child sees it: children each in a PID namespace of its own, `unshare -p`, can log the same pid, so give each a log
of its own there), and read the real state back. A refusal raises `TypeError`, which the code under test may catch
(`except Exception`) and then take another branch, so name a file in `BT_PRCTL_LOG` and read it after the run. A
`refused` line means the run did not model the policy, whatever its outcome, and the `answered` lines count answers in
every process the shim acted in. About that log:

- Name it by an absolute path. A relative one named at import is read as it was where the shim was imported (one named
  only later, or another, is read in the working directory of each line), or, with no working directory then, in the
  first working directory a line finds (a line before any is lost), whether or not that line could be written there.
- However it is named, it stays that path name, not that file: each line opens the name again, so the directory and the
  file must keep their identity for the run. One renamed or replaced sends later lines to whatever has the name then,
  with nothing lost or said, an absolute name too.
- A line the shim cannot write is counted in `shim.LOG_LOST` and said on standard error where it can be, and the answer
  or refusal is given all the same. Read `LOG_LOST` too: a log with lines missing reads as fewer refusals.
- `LOG_LOST` counts what this process lost, a forked child starting from its parent's count. A child that cannot write
  the log (another uid: make the file writable by it) says so only on its own standard error.
- A new program started in another working directory (`subprocess` with `cwd=`) imports the shim itself, so it reads a
  relative name there and writes a whole log of its own, with nothing lost or said. A forked child does not: it keeps
  the name its parent resolved.
- A child started without `BT_PRCTL_LOG` (`env={}`, `env -i`) is answered and not logged at all, so count the answers the
  run must have made.

The neutral control is the same shim with `MATCH = None`, under
which every call is made and the state changes:

```sh
cd "${S:?}" && : > prctl.log && BT_PRCTL_LOG="$S/prctl.log" python3 -I -c '
import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as shim
shim.MATCH = None if sys.argv[2] == "None" else int(sys.argv[2])
libc = ctypes.CDLL(None, use_errno=True)
print(libc.prctl(4, 0, 0, 0, 0), libc.prctl(ctypes.c_int(4), 0, 0, 0, 0), "answered", shim._Prctl.answered,
      "dumpable", libc.prctl(3, 0, 0, 0, 0), "same object", libc.prctl is libc.prctl)
if shim.MATCH is not None:  # a c_int subclass whose value says another number than ctypes passes: refused
    class Option(ctypes.c_int):
        value = property(lambda self: str(ctypes.c_int.value.__get__(self)))
    try:
        libc.prctl(Option(4), 0, 0, 0, 0)
    except TypeError:
        print("a c_int subclass: TypeError, dumpable", libc.prctl(3, 0, 0, 0, 0))' "$S" 4
rc=$?  # the run's own status, kept past the summary line
echo "log: $(grep -c ' answered' prctl.log) answered, $(grep -c ' refused' prctl.log) refused"
(exit "$rc")
```

It prints `0 0 answered 2 dumpable 1 same object True`, `a c_int subclass: TypeError, dumpable 1` and `log: 2 answered,
1 refused`, and exits with the Python's status (a shim it cannot import is 1, not the summary line's 0); with `None` for the last `4`, `0 0 answered 0 dumpable 0 same object True` and `log: 0 answered, 0 refused`.
While it is active, a call through a typed prctl (`argtypes`, `errcheck` or a `restype` of its own: a `c_ubyte` would
turn 260 into 4) raises `TypeError`, as do a call whose option is passed in another form (`2**32 + 4`, which the native
call would receive as 4, or a `c_int` subclass whose `value` says another number than ctypes passes) and a matched call
that is not five C ints (`1 << 100`, a string, two arguments, 1025 of them, a keyword argument); every other call,
keywords included, goes to the real function unchanged; the state is then left as it was.

This models the answer, not the mechanism. Where the mechanism matters, install a real filter. A filter binds the
thread that installs it and every thread and process that thread starts afterwards, not threads already running. So
install it in the thread that makes the call, before the call: a worker that was running already makes its calls
unanswered (`SECCOMP_FILTER_FLAG_TSYNC` binds the process's running threads too; `errno0` does not use it, so call
`errno0` in the worker, or in the thread that starts it, before it does). To keep the filter from threads and processes
the probe does not mean, match it on the call's arguments, or start them before it is installed. Here `getdents64`
answers 0 (an empty listing, no error) on descriptors from a minimum up only (a 64-bit x86_64 interpreter, read from
its own executable, since `uname`'s machine follows the personality, `i686` under `setarch i686`: elsewhere, i386 and
x32 included, errno0 refuses, with `errno0.nnp` already read, and a 32-bit or x32 program the process starts is not
matched; 6 in the check below, where 3 to 5 are free). A descriptor is a C `int`: the filter reads the argument's low
32 bits, lets a negative one through, and compares the rest unsigned. Every listing it matches answers empty, not only
the one the probe means: CPython's `os.listdir(fd)` lists a duplicate of the descriptor, which takes the lowest free
number, higher or lower than the one given: occupy every descriptor below the minimum (as the check below does), or
confirm which descriptor the call received. The interpreter's own module search lists directories too. So import every
module the run needs before installing it, and show that the answer reached the call meant. With `CAP_SYS_ADMIN` (root,
unless its capabilities were dropped, as in many containers) it is installed alone; without it the kernel requires
`NO_NEW_PRIVS` as well, which every descendant inherits. `errno0.nnp` says whether it is in effect, set here or
inherited from the parent, and `errno0.nnp_set` whether the helper set it; the report says both:

```python
# $S/errno0.py: SECCOMP_RET_ERRNO with data 0 for one system call (x86_64) whose first argument, a C int such as a
# descriptor, is at least MIN: the call returns 0 and is not made. The low 32 bits are read as the int; a negative one
# (sign bit set) is let through, and the rest are compared unsigned. The filter binds the calling thread and every
# thread and process it starts afterwards; threads already running are not filtered (no SECCOMP_FILTER_FLAG_TSYNC). With
# CAP_SYS_ADMIN (root, unless its capabilities were dropped) it is installed alone; without, the kernel asks for
# NO_NEW_PRIVS too, which every descendant inherits: a setuid or file-capability program then runs without its
# privileges. errno0.nnp_set is True when it had to set NO_NEW_PRIVS (also when the filter then failed: it cannot be
# unset, and the error says so); errno0.nnp is whether NO_NEW_PRIVS is in effect afterwards, set here or inherited.
import ctypes, os, struct


def errno0(nr, minimum=0):
    ins = [(0x20, 0, 0, 4), (0x15, 0, 6, 0xC000003E),  # arch is x86_64, else allow
           (0x20, 0, 0, 0), (0x15, 0, 4, nr),           # this call, else allow
           (0x20, 0, 0, 16), (0x45, 2, 0, 0x80000000),  # its first argument's low 32 bits; negative: allow
           (0x35, 0, 1, minimum),                       # >= MINIMUM (unsigned, now that it is not negative), else allow
           (0x06, 0, 0, 0x00050000), (0x06, 0, 0, 0x7FFF0000)]  # SECCOMP_RET_ERRNO | 0; SECCOMP_RET_ALLOW

    class Prog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *i) for i in ins))
    prog = Prog(len(ins), ctypes.addressof(code))
    libc = ctypes.CDLL(None, use_errno=True)
    errno0.nnp_set = False
    errno0.nnp = libc.prctl(39, 0, 0, 0, 0) == 1  # known before any refusal below, then read again after
    with open("/proc/self/exe", "rb") as exe:  # the interpreter's own ABI: uname's machine follows the personality
        head = exe.read(20)
    if head[:6] != b"\x7fELF\x02\x01" or head[18:20] != b"\x3e\x00":  # ELF64, little-endian, EM_X86_64: not i386, x32
        raise OSError(95, "errno0 models x86_64 calls only, which this interpreter does not make: not installed")
    if libc.prctl(22, 2, ctypes.byref(prog), 0, 0):  # SECCOMP_MODE_FILTER, with CAP_SYS_ADMIN and no NO_NEW_PRIVS
        if ctypes.get_errno() != 13 or libc.prctl(38, 1, 0, 0, 0):
            raise OSError(ctypes.get_errno(), "the filter was not installed")
        errno0.nnp_set = True  # EACCES: no CAP_SYS_ADMIN, so NO_NEW_PRIVS first; it cannot be unset
        if libc.prctl(22, 2, ctypes.byref(prog), 0, 0):
            errno0.nnp = True
            raise OSError(ctypes.get_errno(), "the filter was not installed, and NO_NEW_PRIVS is now set")
    errno0.nnp = libc.prctl(39, 0, 0, 0, 0) == 1  # PR_GET_NO_NEW_PRIVS: in effect now, set here or inherited
    errno0.keep = (code, prog)
```

```sh
cd "${S:?}" && python3 -I -c '
import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); from errno0 import errno0
held = [os.open("/", os.O_RDONLY) for _ in range(3)]  # the three lowest free (a parent, or ctypes, can hold some)
low, minimum = held[0], held[-1] + 1                  # every descriptor below MINIMUM is now taken
if os.path.lexists(f"/proc/self/fd/{minimum}"):       # the first listing below must get MINIMUM itself
    sys.exit(f"NOT PROBED: descriptor {minimum}, the next after {held}, was open already")
errno0(217, minimum)                                  # getdents64 on MINIMUM and up answers 0
hidden = len(os.listdir("/proc"))
print(f"listing on fd {minimum}:", hidden, "entries, no error")
os.close(low)                                         # the next listing gets LOW, below MINIMUM
shown = len(os.listdir("/proc")) > 0
print(f"listing on fd {low}:", shown)
libc, buf = ctypes.CDLL(None, use_errno=True), ctypes.create_string_buffer(4096)
refused = (libc.syscall(217, -1, buf, 4096), ctypes.get_errno())
print("fd -1:", refused[0], "errno", refused[1], "| no_new_privs:", errno0.nnp, "set here:", errno0.nnp_set)
if (hidden, shown, refused) != (0, True, (-1, 9)): sys.exit("the filter did not answer as it should")' "$S"
```

It prints `listing on fd 6: 0 entries, no error`, then `listing on fd 3: True`, then `fd -1: -1 errno 9 | no_new_privs:
False set here: False` with `CAP_SYS_ADMIN` (`True set here: True` without it, as an ordinary user or a root without it)
(6 and 3 where descriptors 3 to 5 were free; the numbers are the descriptor after the three it takes, and the first of
them, so 7 and 4 on a Python whose `import ctypes` keeps a descriptor open, as uv's builds of 3.14.6 and 3.15.0b4 do): a
negative descriptor is let through; under `setpriv --no-new-privs` the last line ends `no_new_privs: True set here:
False`. Started with the descriptor after those three already open (a parent can leave one so), it stops with `NOT
PROBED: descriptor N, the next after [...], was open already`, exit 1, before the filter. Each such answer is worth a
hypothesis wherever code observes its own state through a call: a readback, its own pid, a directory listing, its uid (`errno0` cannot be relied on for those that take no argument, a pid or a uid:
it looks at the first argument, and answers by what is left in it).
Look for an observation the kernel makes without an answer the policy picks, such as a path through `/proc/self`, or an
entry the code knows must be listed.

**An unprivileged run inside a disposable namespace.** Many claims hold only for an ordinary user: what a child of the
same uid may trace, signal or read. Run as root in a PID and mount namespace of the run's own, bind the scratch
directory to `/mnt` (another uid may not be able to reach `$S`), and drop to the uid for the command alone. Keep a
command after it, so the shell, not the code under test, is the namespace's first process. `SNAP`, when set, is a tar
of the code under test, from the hand-off's copy, which leaves no file out (`git --git-dir="$S/review.git" archive --format=tar
-o "$S/snap.tar" "$HEAD_SHA"`):

```sh
id=$(python3 -I -S -c 'import grp, os, pwd  # a uid and gid with no account and no process here: not the user, nor a service
used = {n for a in pwd.getpwall() for n in (a.pw_uid, a.pw_gid)} | {g.gr_gid for g in grp.getgrall()}
for p in filter(str.isdigit, os.listdir("/proc")):  # each of its ids: real, effective, saved, filesystem, and its groups
    try: used |= {int(n) for l in open(f"/proc/{p}/status", "rb") if l.startswith((b"Uid:", b"Gid:", b"Groups:")) for n in l.split()[1:]}
    except OSError: pass  # it has ended
print(next(n for n in range(47113, 60000) if n not in used))') ||
  { printf '%s\n' "NOT PROBED: no free uid found"; exit 4; }
u=$(mktemp -d "$S/u.XXXXXX") && mkdir "$u/tree" "$u/tmp" && chown "$id:$id" "$u/tree" "$u/tmp" "$u" ||  # new, and
  { printf '%s\n' "NOT PROBED: cannot make a directory for uid $id under $S"; exit 4; }  # these three alone: no -R
py=$(python3 -I -S -c "import sys; print(sys.executable + 'x')") && py=${py%x}  # x: a trailing newline kept; absolute,
# the interpreter itself: a venv's link, not a shim; -I -S: no startup code, PYTHONPATH's or a venv's, runs as root
case $py in /*) ;; *) printf '%s\n' "NOT PROBED: no interpreter path ('$py')"; exit 4 ;; esac
m=$(cd -P /mnt && pwd -P && echo x) && m=${m%?x} ||  # x: a trailing newline kept
  m=/mnt  # where the mount lands: /mnt can be a link (ostree's /mnt -> var/mnt)
rest=$py res= n=0  # resolved one component at a time: every path a link leads through is kept out of /mnt
while [ -n "$rest" ]; do
  while case $rest in /*) true ;; *) false ;; esac; do rest=${rest#/}; done
  c=${rest%%/*}; case $rest in */*) rest=${rest#*/} ;; *) rest= ;; esac
  case $c in "" | .) continue ;; ..) res=${res%/*}; continue ;; esac
  case $res/$c in /mnt | /mnt/* | "$m" | "$m"/*)
    printf '%s\n' "NOT PROBED: $py is under /mnt, which this run mounts over"; exit 4 ;; esac
  if [ -L "$res/$c" ]; then  # a link: its target walked in its place, from / or from here
    n=$((n + 1)); l=$(readlink -- "$res/$c" && echo x) && [ "$n" -le 40 ] ||  # x: a trailing newline kept
      { printf '%s\n' "NOT PROBED: $py: cannot resolve $res/$c (or more than 40 links)"; exit 4; }
    l=${l%?x}; case $l in /*) res= ;; esac; rest=$l/$rest
  else
    res=$res/$c
  fi
done
unshare -pfi --mount-proc --kill-child=SIGKILL env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin bash -c '  # no BASH_ENV
  for f in /proc/"$BASHPID"/fd/*; do f=${f##*/}; [ "$f" -le 2 ] || eval "exec $f>&-"; done  # a descriptor open for
  # writing outlives a read-only mount: none is inherited, and the code gets /dev/null and a file of its own below
  fail() { printf "NOT PROBED: %s\n" "$1"; exit 4; }
  id=$2 snap=$4
  if [ -n "$snap" ]; then exec 6< "$snap" || fail "cannot read $snap"; fi  # opened here, where its path still leads to it
  run() {  # run CMD...: as that uid, with nothing of root left to it
    setsid -w setpriv --reuid="$id" --regid="$id" --clear-groups --no-new-privs \
      env -i PATH=/usr/bin:/bin HOME=/mnt/tmp TMPDIR=/mnt/tmp "$@" 6<&- 7<&-
  }
  mount --make-rprivate / && mount --bind "$0" /mnt && cd /mnt/tree || fail "cannot mount $0 on /mnt"
  while read -r _ _ _ _ point opts _; do  # every other mount read-only, its other options kept: a mount namespace
    printf -v point %b "$point"           # alone leaves the whole filesystem writable (mountinfo writes a space \040)
    case $point in "$3" | "$3"/* | /proc | /proc/*) continue ;; esac  # the run'"'"'s own two, and what they cover
    mount -o "remount,bind,ro${opts#r[ow]}" none "$point" 2> /dev/null  # fails for one another mount covers: judged below
  done < <(cat /proc/self/mountinfo)
  "$1" -I -S -c "if 1:  # what counts is the result: no mount that a path still leads to can be written
    import os, re, sys
    for line in open(\"/proc/self/mountinfo\", \"rb\"):
        point = re.sub(rb\"\\\\([0-7]{3})\", lambda m: bytes([int(m[1], 8)]), line.split()[4])
        if any(point == own or point.startswith(own + b\"/\") for own in (os.fsencode(sys.argv[1]), b\"/proc\")): continue
        try: flags = os.statvfs(point).f_flag
        except (FileNotFoundError, NotADirectoryError): continue  # covered by another mount
        if not flags & os.ST_RDONLY: sys.exit(f\"{point} can still be written\")" "$3" || fail "not every other mount is read-only"
  [ ! -d /dev/shm ] || mount -t tmpfs -o nosuid,nodev,mode=1777 none /dev/shm || fail "cannot mount /dev/shm"
  : > /mnt/out && exec 7< /mnt/out || fail "cannot make its output file"
  if [ -n "$snap" ]; then  # unpacked by that uid itself, behind the same wall: its files are its own with no chown
    run tar -xf - <&6 > /mnt/out 2>&1 || { cat <&7; fail "uid $id cannot unpack $snap"; }
  fi
  < /dev/null > /mnt/out 2>&1 run \
    "$1" -c "import os; print(\"uid\", os.getuid(), \"pid\", os.getpid(), \"cwd\", repr(os.getcwd()))"
  rc=$?; cat <&7; echo "rc=$rc"; exit "$rc"' "$u" "$py" "$id" "$m" "${SNAP:-}"  # the interpreter under test, by its path
```

It prints `uid 47113 pid 28 cwd '/mnt/tree'` (the first free uid from 47113, and a pid that varies with the number of
mounts) and `rc=0`, and `unshare` exits with the command's status. The working directory is the physical one, by its
`repr`: where `/mnt` is a link, the directory it leads to, `'/var/mnt/tree'` for ostree's, and a newline in it as `\n`.

The interpreter is passed by its absolute path, read from `sys.executable` before `cd /mnt/tree`: a relative one, from a
`.` in PATH, would name another file there; a version manager's shim, pyenv's or mise's, would choose another
interpreter under `env -i`; and `env -i`'s PATH would choose `/usr/bin`'s, which need not be the one under test.

These are NOT PROBED, never a pass:

- exit 4: an interpreter under `/mnt`, or under where `/mnt` leads when it is a link, by its path or by where its links
  lead, since the run mounts over it; as are an empty path and a setup that failed (the directory not made, or not given
  to that uid, or `SNAP` not unpacked), no free uid, or a mount that
  can still be written;
- rc 126, `Permission denied`: an interpreter that uid cannot reach;
- `Operation not permitted`: the run was started by an ordinary user. It needs root where it starts (creating the PID,
  IPC and mount namespaces, and the bind mount, take `CAP_SYS_ADMIN`). `unshare` says so, or `chown` before it.

A PID and mount namespace is not a sandbox: on its own it leaves the whole filesystem in reach. So the run has a uid
with no account, not 1000, which on many machines is the user's own and could write their checkout, read their keys and
reach their session's sockets (files of a removed account or of a container can still have its number, and be read);
and every mount but `/mnt`, `/proc` and a new `/dev/shm` is read-only in it. A read-only mount stops neither a
descriptor already open for writing nor root, so the code inherits none (its output goes to a file in the scratch
directory, printed when it ends), has no terminal, and runs under `NO_NEW_PRIVS`: a setuid program such as `sudo` runs
without its privileges. A probe about a setuid program needs `--no-new-privs` taken out, and then a disposable machine
or container with nothing of the user's in it. The code can still read what every user may read, use the network and
talk to services open to every user, so this is for the project's own code, not for hostile code. Before any of that,
root runs two things: the `python3` that PATH finds, to pick the uid and to name the interpreter, and that interpreter,
to check the mounts, both with no startup code (`-I -S`). So start the recipe with a PATH whose `python3` you would run
as root: not a wrapper from the project under test. A test that writes to `/tmp` by name gets `Read-only file system`
(`TMPDIR` names a directory it can write), and one that looks its own user up finds none (`whoami`, Python's
`getpass.getuser()` and `pwd.getpwuid()`): that is the run's doing, not the project's. The run has an IPC namespace of
its own (`-i`), so shared memory it leaves behind ends with it.

The directory is new on each run, and only it and its two subdirectories change owner. Never hand a tree over with
`chown -R`: it crosses a mount an earlier probe left inside, and a local `git clone` hard-links its object files to the
repository it came from, so the owner of the user's own files changes with the clone's.

Against the host's `/proc`, as an ordinary user and as CI runs one, use a mount namespace alone (`unshare -m`, which
needs root as well). In a user namespace that maps only that uid (`unshare --user --map-current-user`, where `unshare
--help` lists it), a check that reads ownership can refuse where it should pass. Files the uid writes to must be its
own: an events file created by root cannot be appended to by another uid. There too, use a uid with no account and make the
other mounts read-only, as above.

**Kept counterexamples, rerun on every head (step 5).** Record each run as one tab-separated line: its name, its outcome
(passed, skipped, failed), the reason's whole text, and what it left running, each field with a backslash, a tab, a
newline and a carriage return written as `\\`, `\t`, `\n` and `\r` (a skip's reason is the message the runner printed
for it, not its first words: `required command unavailable: git` and `... unshare` are two reasons). Compare the last
run's lines with this run's:

```python
# $S/compare_runs.py OLD NEW [COUNT]: each file has one tab-separated line per run: its name, its outcome (passed,
# skipped, failed), the reason's whole text, and what it left running (a backslash, tab, newline and carriage return
# in a field written as \\, \t, \n and \r). Prints each run whose line changed, the runs OLD had that NEW lacks
# (exit 1 if any), each new run, and each that failed in both alike. A usage error, a report it cannot write, a file
# that cannot be read, one with no record or a BOM, or one with a line of another shape (an empty line is allowed), a
# backslash in a field that is not one of those escapes, a skipped run with no reason (empty, or only spaces and escaped
# tabs, newlines and carriage returns), or a name twice, is refused: exit 2. So is an OLD that does not hold COUNT runs,
# when COUNT is given.
import os, re, sys


def encoded(text, stream):  # the stream's own encoding, escaped where it cannot say a character; UTF-8 where it
    try:                       # cannot be used so (an unknown codec, or one like idna that takes no error handler)
        return text.encode(getattr(stream, "encoding", None) or "utf-8", errors="backslashreplace")
    except (UnicodeError, LookupError):
        return text.encode("utf-8", errors="backslashreplace")


def say(message):  # a diagnostic, best effort, straight to descriptor 2: nothing buffered that could fail again at
    try:           # exit and turn exit 2 into 120
        os.write(2, encoded(f"{message}\n", sys.stderr))
    except OSError:
        pass


ESCAPED = re.compile(r"(?:[^\\]|\\[\\tnr])*")  # a field: no backslash but \\, \t, \n and \r
OUTCOMES = ("passed", "skipped", "failed")


def decoded(field):  # each escape read once, from the left: \\\t is a backslash and a tab
    return re.sub(r"\\([\\tnr])", lambda m: {"t": "\t", "n": "\n", "r": "\r"}.get(m[1], m[1]), field)


def load(path):
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as source:
            lines = source.readlines()
    except OSError as error:  # missing or unreadable: no comparison was made, so not exit 1 (a change)
        say(f"{path}: cannot be read: {error.strerror or error}")
        sys.exit(2)
    if not any(line != "\n" for line in lines) or lines[0].startswith("\ufeff"):  # nothing recorded, or a BOM
        say(f"{path}: no record, or a byte order mark before the first: refused")
        sys.exit(2)
    runs = {}
    if not lines[-1].endswith("\n"):  # every record ends with a newline: a last line without one was cut short
        say(f"{path}:{len(lines)}: cut short, no newline at its end: refused")
        sys.exit(2)
    for number, line in enumerate(lines, 1):
        if line.startswith("\ufeff"):  # a byte order mark on any line (a file joined from one written with it)
            say(f"{path}:{number}: a byte order mark: refused")
            sys.exit(2)
        if line in ("\n", ""):  # an empty line; one of spaces or tabs is not a record, and is refused below
            continue
        fields = line.rstrip("\n").split("\t")  # lines end at \n alone: a raw \r stays in its field, and is refused
        if (len(fields) != 4 or not fields[0] or fields[1] not in OUTCOMES or "\r" in line
                or not all(ESCAPED.fullmatch(f) for f in fields)):
            say(f"{path}:{number}: not a record (name, outcome, reason, left running): {line!r}")
            sys.exit(2)
        if fields[1] == "skipped" and not decoded(fields[2]).strip():  # a skip says why it skipped
            say(f"{path}:{number}: {fields[0]} skipped with no reason: refused")
            sys.exit(2)
        if fields[0] in runs:
            say(f"{path}:{number}: {fields[0]} recorded twice")
            sys.exit(2)
        runs[fields[0]] = fields[1:]
    return runs


if len(sys.argv) not in (3, 4) or not all(re.fullmatch("[0-9]{1,9}", c) for c in sys.argv[3:]) or sys.stdout is None:
    say("usage: compare_runs.py OLD NEW [COUNT], with a standard output")  # no comparison
    sys.exit(2)
old, new = load(sys.argv[1]), load(sys.argv[2])
if len(sys.argv) == 4 and len(old) != int(sys.argv[3]):  # OLD cut short at a line's end reads as fewer runs
    say(f"{sys.argv[1]}: {len(old)} runs, not {sys.argv[3]}: refused")
    sys.exit(2)
changed = [n for n in sorted(new) if n in old and old[n] != new[n]]
missing = sorted(old.keys() - new.keys())
report = [f"{n}: was {old[n]}, now {new[n]}" for n in changed] + [f"{n}: not rerun" for n in missing]
report += [f"{n}: new, {new[n]}" for n in sorted(new.keys() - old.keys())]
report += [f"{n}: still {new[n]}" for n in sorted(new) if new[n][0] == "failed" and old.get(n) == new[n]]
report.append(f"{len(new.keys() & old.keys())} compared, {len(changed)} changed, {len(new.keys() - old.keys())} new, "
              f"{sum(new[n][0] == 'failed' for n in new)} failed now")
data = encoded("".join(line + "\n" for line in report), sys.stdout)
try:  # written to the descriptor, each byte accounted for: a buffered or unbuffered write can lose it silently
    sys.stdout.flush()
    while data:
        data = data[os.write(sys.stdout.fileno(), data):]  # BlockingIOError (a full nonblocking pipe) is an OSError
except OSError as error:  # the report did not reach its reader (a full disk, a closed or full pipe): not exit 1
    say(f"compare_runs.py: could not write the report: {error.strerror or error}")
    sys.exit(2)  # nothing is left in stdout's buffer (written with os.write), so the flush at exit cannot fail
sys.exit(1 if changed or missing else 0)
```

A changed line is not a failure by itself: a fix can change a reason's text. Each one is read and explained in the
report. Nor is exit 0 a pass: it says that no line changed, and a counterexample that still fails has not changed.
Compare each outcome with the one the inventory expects on a fixed head. A usage error, a report that cannot be written,
a file that cannot be read, one with no record or a byte order mark, or a damaged file (a line of another shape, one of
only spaces or tabs among them, a raw carriage return, a backslash that is not one of the four escapes, a lone one at a
field's end included, a skipped run whose reason is empty or only blanks, or a name recorded twice) is refused with exit
2, so it cannot read as unchanged; a passed or failed run may have an empty reason. Bytes that are not UTF-8 are kept
and compared as they are. A file cut short inside its last line (no newline at its end) is refused, as is a byte order
mark on any line. A file cut short at a line's end cannot be told from one with fewer runs: its lost runs read as new
(exit 0) or not rerun, so give COUNT, the number of runs OLD should hold (recorded when it was made, or the inventory's
then): another number is exit 2. On a nonblocking standard output, a write that would block is exit 2, not waited for,
so a report larger than the pipe is exit 2 unless its reader keeps up, which can let it through: give it a blocking
output, or a file. Exit 2 is the script's: where Python cannot start at all (an unknown `PYTHONIOENCODING`, say), it
exits 1 before the script runs, so run it with `python3 -I`, which ignores such variables.

**A stand-in probed where the real case is unavailable (step 2).** Where the test's case for the real condition needs
a tool (`unshare` for a namespace, say), make that tool absent and run the regression against the stand-in. Links to
the other commands in a new PATH directory are not enough: a command reached through a link starts from the link's
directory, so one that finds its own files beside itself (a virtual environment's `python` its `pyvenv.cfg`, a
launcher its configuration) behaves differently. Overlay the directories that hold the tool instead, each with itself
plus a whiteout for the tool, in a mount namespace of the run's own:

```sh
# $S/hide.sh [-n] [--] TOOL CMD...: CMD run with TOOL absent. In a mount namespace of CMD's own, each PATH directory
# that holds TOOL is overlaid with itself plus a whiteout for TOOL, and the working directory is taken again through
# the overlays: TOOL is then not there in those directories (a lookup, a run by name, by a path in one of them or as
# ./TOOL from one: ENOENT, as for a missing command), while PATH, and every other file at its own path, stay as they
# were. A copy of TOOL outside them, or the target of a link to it, still runs by its own path. -n is its neutral
# control: the same namespace and the same overlays, with no whiteout, so TOOL is still there. A write into an
# overlaid directory goes to the namespace's own tmpfs, and is gone when CMD ends. The script's own commands come from
# the system's directories, never from PATH or an exported bash function of the same name (dropped first, so CMD does
# not get it either); CMD gets the environment it was given (PATH and OLDPWD as they were, unset if they were unset;
# IFS, SHLVL, _ and PWD as a shell sets them, and under dash no entry whose name is not a shell name), since every
# name the script sets starts _hide_ (one of those in the environment is NOT PROBED). S, the scratch directory, must
# be exported. Needs root where it starts (the namespace, the mounts, the whiteout), and directory names, S's too,
# without a space, tab, newline, backslash, comma, colon or double quote. Its verdict is a line on standard error that
# starts "hide:": NOT PROBED (exit 4) or "could not" (exit 3) when CMD did not run; "running CMD" just before the
# shell execs CMD: tried, not started, for a CMD that cannot start (not found, not executable) exits 127 or 126 from
# that shell, its message after the line; otherwise the exit status is CMD's own.
_hide_pc=${POSIXLY_CORRECT-} _hide_pcset=${POSIXLY_CORRECT+1}  # bash: an assignment, which no function can replace,
POSIXLY_CORRECT=1  # puts it in POSIX mode, where unset, a special builtin, comes before a function of any name
unset -f [ cd chmod chown command echo env grep ls mkdir mknod mktemp mount printf pwd read test type unshare \
  : . break continue eval exec exit export readonly return set shift times trap unset  # imported (bash): dropped
if [ -n "$_hide_pcset" ]; then POSIXLY_CORRECT=$_hide_pc; else unset POSIXLY_CORRECT; fi  # as it was
_hide_neutral=; [ "$1" = -n ] && { _hide_neutral=1; shift; }
[ "$1" = -- ] && shift  # then TOOL, even one named -n or --
[ $# -ge 2 ] || { echo "hide: NOT PROBED: usage: hide.sh [-n] [--] TOOL CMD..., with a command to run" >&2; exit 4; }
_hide_tool=$1; shift
case $1 in -*)  # exec reads it as its own option where /bin/sh is bash ("exec --" runs nothing, status 0)
  printf '%s\n' "hide: NOT PROBED: the command '$1' starts with -: give it by its path (./$1)" >&2; exit 4 ;;
esac
[ -n "${PATH+x}" ] ||  # a shell started without PATH gives itself a default; one that does not cannot say what to hide
  { echo "hide: NOT PROBED: PATH is unset, and this shell has no default for it" >&2; exit 4; }
_hide_orig=$PATH; PATH=/usr/sbin:/usr/bin:/sbin:/bin
{ env -0 > /dev/null && printf '_hide_\0' | grep -zq '^_hide_'; } 2> /dev/null ||
  { echo "hide: NOT PROBED: no env -0 or grep -z here" >&2; exit 4; }
if env -0 | grep -zq '^_hide_'; then  # its own names, inherited (one entry each, newlines in a value inside it)
  echo "hide: NOT PROBED: the environment has a name that starts _hide_, which this script uses" >&2; exit 4
fi
case ${S:-} in
  /*) ;;
  *) echo "hide: NOT PROBED: S is not set to an absolute path: export S, the scratch directory" >&2; exit 4 ;;
esac
case $_hide_tool in
  */* | "" | mount | mknod | mkdir | chown | chmod)  # not a name, or one this script still runs after an overlay
    printf '%s\n' "hide: NOT PROBED: '$_hide_tool' is not a command name this script can hide" >&2; exit 4 ;;
esac
_hide_u=$(command -v unshare) && _hide_m=$(command -v mount) && _hide_k=$(command -v mknod) &&
  _hide_d=$(command -v mkdir) && _hide_co=$(command -v chown) && _hide_cm=$(command -v chmod) ||
  { echo "hide: NOT PROBED: no unshare, mount, mknod, mkdir, chown or chmod" >&2; exit 4; }
"$_hide_u" -m /bin/true 2> /dev/null || { echo "hide: NOT PROBED: no mount namespace here" >&2; exit 4; }
grep -qw overlay /proc/filesystems || { echo "hide: NOT PROBED: no overlayfs here" >&2; exit 4; }
case $S in *[" ""	"\\,:\"]* | *"
"*)  # the overlay's upper and work directories are under it, in the same options
  echo "hide: NOT PROBED: S has a space, tab, newline, backslash, comma, colon or double quote in its name" >&2
  exit 4 ;;
esac
_hide_t=$(mktemp -d "$S/hide.XXXXXX") || { echo "hide: could not make a directory under S" >&2; exit 3; }
exec "$_hide_u" -m /bin/sh -c '
  _hide_m=$1 _hide_k=$2 _hide_d=$3 _hide_t=$4 _hide_tool=$5 _hide_orig=$6 _hide_neutral=$7 _hide_co=$8 _hide_cm=$9
  shift 9
  _hide_pwd=${PWD-} _hide_pwdset=${PWD+1} _hide_old=${OLDPWD-} _hide_oldset=${OLDPWD+1}  # CMD gets them back
  _hide_fail() { printf "hide: could not %s\n" "$1" >&2; exit 3; }  # every setup failure: a verdict line, exit 3
  _hide_here=$(pwd -P && echo x) || _hide_fail "read the working directory"
  _hide_here=${_hide_here%?x}  # x: a trailing newline in the name is kept
  case $_hide_here in //*) _hide_here=/${_hide_here#"${_hide_here%%[!/]*}"} ;; esac  # bash keeps a leading //
  "$_hide_m" --make-rprivate / || _hide_fail "make its mounts private"  # shared, they reach the host
  "$_hide_m" -t tmpfs none "$_hide_t" || _hide_fail "mount its tmpfs"
  _hide_rest=$_hide_orig _hide_n=0 _hide_list="
"
  _hide_entry() {  # one form of a PATH entry, as a lookup reads it: listed if it holds the tool, else checked
    _hide_p=$1
    if [ -d "${_hide_p:-.}/$_hide_tool" ]; then  # a whiteout would hide the directory and all it holds
      printf "hide: NOT PROBED: %s is a directory, not a command\n" "${_hide_p:-.}/$_hide_tool" >&2; exit 4
    fi
    if [ -e "${_hide_p:-.}/$_hide_tool" ] || [ -L "${_hide_p:-.}/$_hide_tool" ]; then  # a link loop, or dangling
      _hide_dir=$(CDPATH= cd -P -- "${_hide_p:-.}" && pwd -P && echo x) ||  # as [ -e ] reads it: link/..
        _hide_fail "enter $_hide_p"
      _hide_dir=${_hide_dir%?x}
      case $_hide_dir in //*) _hide_dir=/${_hide_dir#"${_hide_dir%%[!/]*}"} ;; esac  # bash keeps a leading //
      [ "$_hide_dir" != / ] ||  # every mount is inside it, and an overlay of / would hide them all
        { printf "%s\n" "hide: NOT PROBED: the PATH entry $_hide_p is /, which this script will not overlay" >&2
          exit 4; }
      case $_hide_dir in *[" ""	"\\,:\"]* | *"
"*)  # mountinfo writes these escaped (\040); the options cannot carry a comma or a double quote; lowerdir splits at :
        printf "hide: NOT PROBED: the directory %s has a %s in its name\n" "$_hide_dir" \
          "space, tab, newline, backslash, comma, colon or double quote" >&2
        exit 4 ;;
      esac
      case $_hide_list in *"
$_hide_dir
"*) ;;  # listed already, through another entry (/bin and /usr/bin): once, in the control as well
      *) _hide_list="$_hide_list$_hide_dir
" ;;
      esac
    else  # absent: only ENOENT; ELOOP stops a run by name, and ENOTDIR can be what it answers last
      _hide_why=$(LC_ALL=C ls -d -- "${_hide_p:-.}/$_hide_tool" 2>&1)
      case $_hide_why in
        *": No such file or directory") ;;
        *) printf "hide: NOT PROBED: the PATH entry %s cannot be searched: %s\n" "$_hide_p" "$_hide_why" >&2; exit 4 ;;
      esac
    fi
  }
  while :; do  # first the list, then the overlays: a whiteout must not change which entries qualify
    _hide_e=${_hide_rest%%:*}
    case $_hide_e in "~" | "~/"*) [ -n "${HOME:-}" ] ||  # bash would read the account'"'"'s home: not this script
      { printf "%s\n" "hide: NOT PROBED: the PATH entry $_hide_e starts with ~ and HOME is not set" >&2; exit 4; } ;;
    esac
    case $_hide_e in  # a leading ~: bash reads the home directory, other programs (execvp, Python) the name itself
      "~") _hide_entry "$HOME"; _hide_entry "~" ;;
      "~/"*) _hide_entry "$HOME/${_hide_e#"~/"}"; _hide_entry "$_hide_e" ;;
      "~"*) printf "%s\n" "hide: NOT PROBED: the PATH entry $_hide_e names another home than HOME" >&2; exit 4 ;;
      -) _hide_entry ./- ;;  # a directory named -, not cd'"'"'s OLDPWD
      *) _hide_entry "$_hide_e" ;;
    esac
    case $_hide_rest in *:*) _hide_rest=${_hide_rest#*:} ;; *) break ;; esac
  done
  while IFS= read -r _hide_dir; do  # the same list in the control: each name has no newline, so one per line
    [ -n "$_hide_dir" ] || continue
    while IFS=" " read -r _hide_x _hide_x _hide_x _hide_x _hide_point _hide_x; do  # a mount inside the directory:
      case $_hide_point in "${_hide_dir%/}"/*)  # the overlay would show what lies beneath it
        printf "%s\n" "hide: NOT PROBED: a mount at $_hide_point, inside $_hide_dir" >&2; exit 4 ;;
      esac
    done < /proc/self/mountinfo
    _hide_n=$((_hide_n + 1))
    _hide_up=$_hide_t/u$_hide_n _hide_wk=$_hide_t/w$_hide_n
    "$_hide_d" "$_hide_up" "$_hide_wk" || _hide_fail "make the overlay'"'"'s directories under $_hide_t"
    "$_hide_co" --reference="$_hide_dir" "$_hide_up" && "$_hide_cm" --reference="$_hide_dir" "$_hide_up" ||
      _hide_fail "give the overlay the owner and mode of $_hide_dir"  # the merged directory shows the upper one
    if [ -z "$_hide_neutral" ]; then
      "$_hide_k" "$_hide_up/$_hide_tool" c 0 0 || _hide_fail "make the whiteout for $_hide_tool"
    fi
    _hide_id=  # the mount the kernel resolves it to, by its id; an inherited descriptor 9 is restored after the group
    { while IFS=":	 " read -r _hide_x _hide_v; do
        [ "$_hide_x" != mnt_id ] || _hide_id=$_hide_v
      done < /proc/self/fdinfo/9; } 9< "$_hide_dir" || _hide_fail "open $_hide_dir"
    _hide_mo= _hide_so= _hide_got=  # its ro, nosuid, nodev, noexec kept
    while IFS=" " read -r _hide_v _hide_x _hide_x _hide_x _hide_x _hide_o _hide_x; do
      if [ -n "$_hide_id" ] && [ "$_hide_v" = "$_hide_id" ]; then  # the last field: the filesystem'"'"'s own options
        _hide_got=1 _hide_mo=$_hide_o _hide_so=${_hide_x##* }
      fi
    done < /proc/self/mountinfo
    [ -n "$_hide_got" ] || _hide_fail "find the mount $_hide_dir is on"
    _hide_fl=
    for _hide_x in ro nosuid nodev noexec nosymfollow; do
      case ,$_hide_mo, in *,$_hide_x,*) _hide_fl=$_hide_fl,$_hide_x ;; esac
    done
    case ,$_hide_so, in *,ro,*)  # a read-only filesystem under a rw mount: ro as well
      case $_hide_fl, in *,ro,*) ;; *) _hide_fl=$_hide_fl,ro ;; esac ;;
    esac
    "$_hide_m" -t overlay overlay -o "lowerdir=$_hide_dir,upperdir=$_hide_up,workdir=$_hide_wk$_hide_fl" "$_hide_dir" ||
      _hide_fail "overlay $_hide_dir"
  done <<_HIDE_LIST_
$_hide_list
_HIDE_LIST_
  [ "$_hide_n" -gt 0 ] ||
    { printf "%s\n" "hide: NOT PROBED: no PATH directory holds $_hide_tool: nothing to hide" >&2; exit 4; }
  CDPATH= cd -P -- "$_hide_here" || _hide_fail "enter the working directory again"  # through the overlays
  if [ -n "$_hide_pwdset" ]; then PWD=$_hide_pwd; else unset PWD; fi  # as CMD would have had them
  if [ -n "$_hide_oldset" ]; then OLDPWD=$_hide_old; else unset OLDPWD; fi
  PATH=$_hide_orig
  if [ -z "$_hide_neutral" ]; then  # found by neither the POSIX lookup nor bash'"'"'s, which reads ~ in PATH
    _hide_hit=$(command -v -- "$_hide_tool") || _hide_hit=  # a file only: a builtin of that name (kill) is not one
    case $_hide_hit in */*) ;; *) _hide_hit= ;; esac
    if [ -n "$_hide_hit" ] || { [ -x /bin/bash ] &&  # no BASH_ENV, and no bashrc (read for ssh, SHLVL unset): a
        BASH_ENV= ENV= /bin/bash --norc -c "type -P -- \"\$0\"" "$_hide_tool" > /dev/null; }; then  # type of its own
      _hide_fail "hide $_hide_tool: still found"
    fi
    case $_hide_list in *"
$_hide_here
"*) if [ -e "./$_hide_tool" ]; then _hide_fail "hide ./$_hide_tool"; fi ;; esac
  fi
  printf "%s\n" "hide: $_hide_n directories overlaid${_hide_neutral:+ (the neutral control)}; running CMD" >&2
  exec "$@"' sh "$_hide_m" "$_hide_k" "$_hide_d" "$_hide_t" "$_hide_tool" "$_hide_orig" "$_hide_neutral" \
  "$_hide_co" "$_hide_cm" "$@"
```

Start it with `sh`, not `bash`: bash under its own name first runs the file `BASH_ENV` names, before the script can do
anything about it. `export S; sh "$S/hide.sh" unshare python3 tools/test_x.py -v Case.test` then runs with no `unshare`
anywhere on PATH: a lookup finds nothing (`command -v` in bash and in dash, `shutil.which`), and a run by name, by its
path in an overlaid directory (`/usr/bin/unshare` when `/usr/bin` holds it and is on PATH), or as `./unshare` from an
overlaid working directory answers ENOENT, as for a missing command. An entry of the tool's name that is a link is
hidden as well, a dangling one or a loop (which would answer ELOOP, not ENOENT), and a PATH entry where the tool is
absent for another reason than ENOENT is NOT PROBED: a loop in the directory's own path (ELOOP stops a run by name
there), or a file used as a directory (ENOTDIR, which a run by name answers when that entry comes last). Only the PATH
directories hide.sh is given that hold the tool are overlaid, so a lookup by name through another PATH (one the command
sets, `env -i`, sudo's `secure_path`) finds a copy in any other directory, and a relative entry (`bin`, `.`, an empty
one) is overlaid as it resolves where hide.sh starts, so a command that changes directory looks it up somewhere not
overlaid: a copy elsewhere, or the target of a link to it in one of them, still runs by its own path, and so does the
tool itself through a descriptor of its directory opened before hide.sh started (`/proc/self/fd/N/TOOL`). Check that
the code under test reaches the tool by name or through a path in an overlaid directory, and that the neutral control's
run found it. The working directory is taken again by its path once the overlays are in place, since a process's
working directory is the directory beneath an overlay mounted on it. Each PATH entry is taken as the kernel resolves
it, the test for the tool included (`cd -P`, with CDPATH ignored: `link/..` is the directory above the link's target),
and each name whole, a trailing newline included. Every other command runs from its own path, beside its own files,
with PATH as it was: with PATH unset, the entries are those of the default the shell gives itself, which it does not
export, so the command still gets no PATH (`env -u PATH sh "$S/hide.sh" -n unshare /usr/bin/env` prints none). The
script refuses to hide `mount`, `mknod`, `mkdir`, `chown` or `chmod`, which it still runs once an overlay is in place,
and is NOT PROBED without a command to run. A command whose name starts with `-` is NOT PROBED (bash's `exec`, where
`/bin/sh` is bash, reads it as its own option: `exec --` runs nothing and returns 0): give it by its path, `./--`. A
tool named `-n`, or `--`, goes after `--`: `sh "$S/hide.sh" -- -n CMD`, and in the control `sh "$S/hide.sh" -n -- -n
CMD`. A tool that is also a shell builtin (`kill`, `printf`) is hidden as a file: a lookup that reports the builtin is
not counted as still found, and the command's shell still runs the builtin. Each run leaves an empty directory under
`$S` (its mount point, inside the namespace only). Read the skip's reason before the result: the real case must skip
for the missing tool, and the stand-in's row must have run. The neutral control is `sh "$S/hide.sh" -n unshare ...`:
the same namespace and the same overlays, with no whiteout, so the real case runs and catches the regression, and what
the overlays alone change (a directory's device number, a rename across directories answering EXDEV) shows in both
runs. Each overlay keeps the `ro`, `nosuid`, `nodev`, `noexec` and `nosymfollow` of the mount the kernel resolves its
directory to (found by the mount id of the directory, opened: the one on top where mounts are stacked, or the one
covering an older mount below it), and `ro` too where the filesystem itself is read-only under a `rw` mount, so a
read-only or noexec directory stays so. It keeps the directory's owner and mode (setgid included), copied with GNU
`chown` and `chmod --reference`; its ACLs, extended attributes and times, and the mount's other attributes (`noatime`,
an idmapping), are the overlay's own, in both runs. The directories are listed before any is overlaid, so a whiteout
cannot change which entries qualify (a link, later on PATH, to the tool it hides), and the control overlays the same
ones. A write into an overlaid directory goes to the namespace's tmpfs and is gone when the run ends. The command gets
the environment it was given, in both runs, apart from what a shell changes on the way, as for any command a shell
starts: `IFS` reset to its default, `SHLVL`, `_`, `PWD` set to the working directory when it was unset or named
another, and, where `/bin/sh` is dash, entries whose names are not shell names dropped (exported bash functions,
`BASH_FUNC_f%%`, among them). Run by bash, it first drops every exported function named like a command it runs, or like
a special builtin (it sets `POSIXLY_CORRECT` for that step, an assignment no function can intercept, so that `unset`
comes before any function, then puts it back as it was): neither the script nor the command runs one, and its last
lookup, by bash, reads no `BASH_ENV` and no bashrc (`--norc`: bash reads one under ssh, with SHLVL unset). A run that
ends with no `hide:` line never reached the script: bash refused its environment first (it does, exit 2, for an
exported function named like a special builtin, `exec`, when POSIXLY_CORRECT is set in it): read it as NOT PROBED,
never as the command's status. Its messages print their text with `printf`, so a backslash in a name is shown as it is.
Its own inner shell is `/bin/sh`, so running hide.sh from bash does not keep them: where the command needs one, pass it
another way (a file the command reads, or a wrapper that defines it); the script's own names all start `_hide_`, and it
puts PATH, PWD and OLDPWD back. A PATH entry with a leading `~` is read both ways: as bash reads it, as HOME, and as
other programs (`execvp`, Python's `subprocess`) do, as a directory named `~`.

The script's verdict is a line on standard error that starts `hide:`.

- `NOT PROBED`, exit 4: the command did not run, because of one of these:
  - not root, no namespace or overlayfs, or S not exported or not an absolute path;
  - a mount inside a directory it would overlay, or `/` as a directory to overlay;
  - a name starting `_hide_` in the environment, or a command whose name starts with `-`;
  - in PATH, a `~user` entry, a `~` entry with HOME unset or empty, or an entry that cannot be searched;
  - PATH unset in a shell that has no default for it, or no PATH directory holding the tool;
  - an entry of the tool's name that is a directory;
  - a directory to overlay, or an S, whose name has a space, tab, newline, backslash, comma, colon or double quote:
    `/proc/self/mountinfo` writes some of these escaped, the overlay's options cannot carry others (a double quote is
    read as quoting them), and `lowerdir` reads a colon as a separator.
- `could not`, exit 3: a setup step failed, and the command did not run. In a chroot whose root is a plain directory, not
  a mount, that is every run: its mounts cannot be made private.
- `hide: ... running CMD`: printed just before the shell execs the command, so it says the command was tried, not that
  it started. One that cannot start exits from that shell (not found: 127, not executable: 126), with the shell's
  message after the line, so show that the test itself ran (its own output) before reading its result. Otherwise the
  exit status is the command's own (pytest's 4 for a usage error stays pytest's).

**Probe defects to avoid.** Each of these made a probe report something its condition did not cause:
- a helper ended before it was in place (a group kill reached it before its interpreter started): wait on a file it
  writes once it is ready, never on a fixed delay;
- a target found by its command line before it became the target: a launcher (`setpriv`, `env`) carries the command
  line of the program it will exec, and still runs as root. Match on the process's own state (its uid, its
  executable);
- a register compared at its full width: a 32-bit argument (a C `int` or `pid_t`) sits in a 64-bit register whose upper
  half is not defined. Mask it to the argument's type;
- a marker matched in the wrong data: a tracer looking for a result line in what its target reads also saw the
  target's own source, which holds the same key;
- a filter, a signal disposition or a limit set in one process and inherited by children the probe did not mean to
  reach (see the filter above);
- a check after the run that met the very race the probe exercised, and read a live process as dead;
- a random-order harness that loaded the test module under a name of its own: the tests that patch the module through
  `sys.modules` failed. Register it under the name the tests import;
- commands nested in quotes inside a queued chain, which broke twice: put each probe's commands in a script file and
  queue the files;
- a filter's answer reaching the interpreter itself: after `errno0` on descriptors 6 and up, an import that had to list
  a package's directory found nothing (`ModuleNotFoundError`). Import first.

## What the first run taught

Each rule added to SKILL.md on 2026-10-03, and the observation behind it.

| Rule | Observation (MoonAliza, 2026-10-03) |
|------|-------------------------------------|
| Principle 2 and the control step: a probe can manufacture a failure | `unshare -rn npx vitest run` produced 3 new failures in `research-collector-protocol`; with loopback up and the network still unreachable, all 706 tests matched the baseline. The 3 were the probe's. |
| Baseline is a set of identifiers, compared with `comm` | The baseline had 74 documented failures; "still 74" would not have shown a swap. Every comparison was done on names. |
| One suite at a time | Vitest runs were timed at 91 to 99 s alone; the flakiness loop and offline run were kept in separate clones and never overlapped with a comparison run. |
| Section 0 item 4: state-changing git only in throwaway paths; copy-then-diff when applying fixes | A `git checkout -- scripts/prepare-fetchproof.mjs` meant for a clone ran in the checkout and discarded an uncommitted fix. |
| Section 0 item 7: install the declared toolchain session-locally and say so | The container had Node 22.22.0; `.node-version` says 24.21.0. Node 24.21.0 was installed under the scratch nvm directory for the run. |
| Section 1: record the environment and what CI steps it cannot run | 74 tests need the Windows native helper; running as root made permission probes void; e2e needs Electron on Windows. |
| Probe 2: read installer warnings | `npm ci` under npm 11 warned that `esbuild` and `electron-winstaller` install scripts were "not yet covered by allowScripts"; under npm 10 the policy does not exist and `EBADENGINE` is only a warning. |
| Probe 3: run the maintainer-only regeneration scripts in the throwaway clone | `generate-research-fixtures.mjs --inventory-only` and `capture-collector-golden.ts` are documented as never-in-CI; both reproduced byte-identical output, which nothing else was checking. |
| Probe 4: success under an unsupported version is a finding | The whole gate passed identically under Node 22. Fixed with `engine-strict=true`. |
| Probe 9: offline install proves nothing; probe provisioning and tests offline instead | `npm ci --offline` failed with `EAI_AGAIN` as expected; the informative results were the kit-preparation script's raw stack without a pin and the clean pass with one. |
| Probe 10: half-made state directories; root voids permission probes | An empty `.build/fetchproof-pin` made every later preparation fail with "not a git repository". Read-only probes were recorded as not probed (root). |
| Probe 12: audit production and development separately | `npm audit`: 8 high; `npm audit --omit=dev`: 0. The decision is about packaging tooling, not the shipped app. |
| Severity: an all-Low result is reported as all-Low | All four findings were Low; the report says so. |
| Report: probe defects, environment, probes-run table, repo-relative repro commands | The first offline result would otherwise have been reported as three findings; scratch paths in commands were useless to the reader. |
| Principle 7 and the *External facts* section: a tool's behaviour is fetched through Fetchproof, not recalled | Two facts the probes could not settle (what npm 11 does with an uncovered install script; whether esbuild's skipped postinstall matters on Windows) had shaped a recommendation. Closed from the owner's pages in a nested kit project (`docs/research/2026-10-03-break-test-external-facts/`, gate PASS, keyless); see `references/fetchproof.md`. |
| Fetchproof rule 2: read doctor's whole verdict | `doctor` at the repository root raised a critical the research did not need: a private-key block in `tests/fixtures/github-tls/leaf.key`. |
| Fix step 6: follow the repository's commit convention | AGENTS.md prescribes a five-part body ("What changed / Why / ... / What you got wrong and fixed"); the fix commits use it. |

## What the second run taught

Each rule added to SKILL.md on 2026-12-02, and the observation behind it (Holdshort, the break tests run during the
review of pull requests #165 to #175).

| Rule | Observation (Holdshort, 2026-12-01 and -02) |
|------|-------------------------------------|
| Section 0 item 9: pin the commit under test, read it from its source, check it at the end | A run was queued with a hand-typed commit id that did not exist, and main moved three times under open pull requests that day: each move needed a new run before the merge. |
| Section 2: queue runs; stop one through a containment its descendants cannot leave and check it is empty; rerun one a restart interrupted | A `pkill` whose pattern matched a queued run stopped it too (2026-12-01); a container restart stopped a run mid-gate (2026-12-02). |
| Probe 4: the oldest version any CI job uses | The package declared Python >=3.12 while a CI job ran the whole gate on 3.10 (finding F4); `uv python install 3.10` made the run possible in 1.6 s. |
| Probe 7: signal targets in process-supervision code | A review found that a watchdog's cleanup sent SIGTERM to the process group id of a command it had already reaped, when only a descendant outside that group was left, so the group was empty and its id free for reuse; a recorder in the project's test showed it as `[[<pid>, 15]]`. No probe had looked for it. No harm to another process was seen or claimed. |
| Probe 8: remove the session's APIs to run another platform's fallback paths | macOS CI failed a test because Python on macOS has no `os.waitid`, so the code took a fallback that no Linux run had taken. The test's scenario, run on Linux with `os.waitid` deleted, failed on the commit before the fix and passed on the fix. |

## What #175's reviews taught

Each rule added to SKILL.md on 2026-12-03, and the observation behind it (Holdshort pull request #175, base `25d5308`,
merged at `2055b3b`: six review rounds, each finding later reproduced by a test written red first and recorded in its
ADR-0006).

| Rule | Observation (Holdshort #175, 2026-12-02 and -03) |
|------|-------------------------------------|
| Principle 9 and section 3A: contract probes from a fresh reader | The break test of the final head held under the oldest CI Python, no network, CRLF, a bare environment, random order and 35 repeats (its report, `research/2026-12-03-pr175-break-test-pack/report.md` in the skills repository). Its probes change the environment. The defects the six review rounds found were in the code's reasoning, and the procedure had no step that looks there, apart from the signal record added after one of them. Among them were a process group id signalled after its leader was reaped, a pidfd opened by pid after the pid could have been reused, `signal.getsignal` taken as the kernel's disposition, and `EPERM` taken as "unsupported". |
| The six reasoning failures | Every reproduced defect of the six rounds fits one of the six: a reusable id taken as identity, check then act, a snapshot taken as proof over time, a library's view taken as the system's, platform semantics, and "attempted" reported as "verified". |
| The venv `.pth` shim in place of `PYTHONPATH` | Holdshort starts its keeper with `sys.executable -E -s`, which a `PYTHONPATH` shim cannot reach. A venv `sitecustomize` did reach it in #175's run; on 2026-12-03 an interpreter whose standard library had its own `sitecustomize` shadowed that, and the `.pth` file reached `-I`, `-E -s` and cleaned-environment starts there. |
| The recorder's `LOGPATH` fallback and `child_state` | A #175 test starts a process with an environment of its own. The recorder read its log path only from `SIGNAL_LOG`, so that process would have gone unrecorded (found, and fixed with a path file, before that run). `child_state` showed whether each pid target was the sender's unreaped child immediately before the call. GPT's review of this revision found that the first version also read a group id as a pid, so groups now get their own fields. |
| Snapshots from `git archive` for a blind reviewer | A clone carries later commits whose messages cite the reviews' findings. |
| Failure 1's stable-handle trace; observers for claims that something did not happen | The pilot of section 3A (`research/2026-12-03-pilot-benchmark/` in the skills repository) missed two findings in which a pidfd was opened by pid after the pid could have been reused. GPT's review of the pilot asked the method to say when a handle is acquired, and to test negative guarantees with an observer. The trace was added after the pilot, so a later benchmark run is not blind to it for those two findings. |

## What #179's break tests taught

Each rule added to SKILL.md on 2026-12-07 and on 2026-12-20, and the observation behind it (Holdshort pull request
#179, each break test on the head about to be merged). The rules of 2026-12-07 come from eleven break tests from
2026-12-03 to -07: the first found a defect in the production change, and the other ten found 39 in the pull
request's own tests. The rules of 2026-12-20 come from three more, on 77f09aa, f92b645 and 5b74ae4 (2026-12-16 to
-19), which found four, three and one in the pull request's own tests.
Rules added in the review of the skill itself have no row here: SKILL.md's *Provenance* lists them.

| Rule | Observation (Holdshort #179) |
|------|-------------------------------------|
| Section 0 item 9: the run after a void one repeats section 3A on the change since | All eleven runs found something, so each one's fixes moved the head and made it void for the new one, and each next run, with a new fresh reviewer, found defects again. |
| Step 2: an outer policy's answer, given at the call | Five false passes came from a call whose answer a policy made up: `PR_SET_DUMPABLE`, `PR_GET_DUMPABLE` and `geteuid()` answered 0 without being made (GPT's rounds 30 to 32), then `getdents64` answered 0, which emptied the `/proc` listing, and `getpid()` answered 1, which pointed an ownership check at pid 1 (the run on 4c109ee). Four were reproduced by answering at the `ctypes` or `os` call the test made. The `getdents64` case used a real filter: installed without matching an argument, it first also emptied the next child's startup listings, and the probe failed for that reason (a probe defect). |
| Step 4: a limit wider than stated is a finding, fixed by stating it | In the run on 4c109ee, three counterexamples passed the test through limits its comments understated: a tracer attached before the runner became non-dumpable, a root service the run's uid could ask to start processes, and a user namespace that does not map root. Each was fixed by stating the limit in the test's comment; none was closed by a change to the test, though the run did not show that none could be. |
| Step 5: keep the counterexamples and rerun them on every later head | Later runs reran the earlier counterexamples (72 compared after the fixes of the run on 4c109ee). After the fixes of the run on 1cd1d18, one outcome changed: a fix made a planted thread's import fail, and the test then failed instead of skipping. That was a failure, not a pass, and only the comparison showed it. |
| Recipes: unprivileged runs in a disposable namespace; probe defects to avoid | From the run on e7eff8b on, several defects reproduced only as an ordinary user under a real-root PID namespace: a child of the same uid that traced the case or the runner, or a setuid helper's child that hid from a scan. The probe defects listed above occurred in the runs on e7eff8b to 4c109ee, each corrected before its result was read. |
| Section 2 (2026-12-20): what each run executed, compared with CI | The project's regression gate stops at its first failure, and its first check is that the clone's hooks are installed. A fresh clone has none, and CI stands that check down. So in the runs on 77f09aa and f92b645, every run of that gate in a clone (each baseline's, and the 3.10, C-locale and 3.14 gate probes) executed one check of 75. The baselines recorded that one failure as the clone's and read the runs as matching. The run on f92b645 found this, and reran the gate probes with the hooks installed: the 3.14 one then failed where its void run had shown only the baseline's failure (see probe 4's row). |
| Section 2 (2026-12-20): a run a time limit stopped, rerun | In the run on 5b74ae4, the background job that ran the queued probes reached its two-hour limit and was stopped during the last probe. Its containment then held no process; the probe was rerun alone from its start, and passed. |
| Probe 4 (2026-12-20): the newest release and pre-release of a range with no upper bound | The project declares `requires-python = ">=3.10"`, and CI ran 3.10 and 3.12. On 3.15.0b4 (the run on 77f09aa), a test's stand-in for a Python without `os.pidfd_open` failed: 3.15's `subprocess` decides at import whether to use it, and the stand-in removed it after that import. On 3.14.6 (the run on f92b645), a test's import guard refused a module that 3.14's `ctypes` imports when a structure is made, and the project's pre-commit gate failed for anyone on Linux with 3.14. Neither showed on the versions CI ran. |
| Step 2 (2026-12-20): a stand-in compared with the condition it replaces | One test stood in for a lock owner that the sweep under test cannot see. Its stand-in failed the four points in turn: it replaced a function no sweep still called (the run on 77f09aa); it refused reads of `/proc` through `open` and `os` but not through `pathlib` or `os.access` (f92b645); it answered EACCES where a process in another PID namespace answers ENOENT (f92b645); and it then hid all of `/proc`, the sweep's own entries included, where only the owner is missing (5b74ae4). Each time a realistic regression of the sweep passed the test; in the last three, it passed wherever the test's real case, a PID namespace, could not be made, and CI's regression job is such a place. The 3.15 stand-in in probe 4's row missed state taken at import. The probe defects of the runs on 77f09aa to 5b74ae4 are the last two in the list above. |
