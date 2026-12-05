#!/bin/sh
# Run a command inside the kicad/kicad:9.0 image with the stock library tables installed
# (the image ships no user config; DRC needs fp-lib-table to check footprints against the libraries).
mkdir -p "$HOME/.config/kicad/9.0"
for t in fp-lib-table sym-lib-table; do
  [ -f "$HOME/.config/kicad/9.0/$t" ] || cp "/usr/share/kicad/template/$t" "$HOME/.config/kicad/9.0/$t"
done
exec "$@"
