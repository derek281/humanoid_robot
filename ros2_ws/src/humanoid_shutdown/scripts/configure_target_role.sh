#!/usr/bin/env bash

ROLE="${1:-}"
DEST="${2:-/etc/humanoid/target_role}"

case "$ROLE" in
    nanopc_t6|jetson_orin_nx)
        ;;
    *)
        echo "ERROR: unsupported target role: $ROLE" >&2
        echo "Allowed roles: nanopc_t6, jetson_orin_nx" >&2
        exit 2
        ;;
esac

DEST_DIR="$(dirname "$DEST")"

mkdir -p "$DEST_DIR" || exit 3

TMP_FILE="${DEST}.tmp.$$"

printf '%s\n' "$ROLE" > "$TMP_FILE" || exit 4

if [ "$(cat "$TMP_FILE")" != "$ROLE" ]; then
    echo "ERROR: role-file verification failed" >&2
    rm -f "$TMP_FILE"
    exit 5
fi

chmod 0644 "$TMP_FILE" || {
    rm -f "$TMP_FILE"
    exit 6
}

mv "$TMP_FILE" "$DEST" || {
    rm -f "$TMP_FILE"
    exit 7
}

echo "PASS: target role configured"
echo "role=$ROLE"
echo "file=$DEST"
