# Only the initial interactive login may own the session. GNOME and other
# desktop tools can run a non-interactive login shell on the same TTY.
case $- in *i*) ;; *) return 0 ;; esac
[ -z "${TENSAKI_LIVE_STARTED:-}" ] || return 0
if [ "$(id -un)" = live ] && [ "$(tty)" = /dev/tty1 ]; then
    export TENSAKI_LIVE_STARTED=1
    exec /usr/local/bin/tensaki-live-session
fi
if [ "$(id -un)" = live ]; then
    case "$(tty)" in
        /dev/tty2|/dev/tty3)
            printf '\033[0m\033[?25h\ntensakiOS Live | Alt+F1 = desktop | fastfetch | nmtui | tensaki-live-tools logs\n'
            ;;
    esac
fi
