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
