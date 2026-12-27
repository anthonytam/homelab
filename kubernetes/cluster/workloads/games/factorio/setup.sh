#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /factorio/config /factorio/mods
cd /factorio/mods

# Use only the pinned mods, including when creating the first save.
enabled=(base)
while IFS='|' read -r archive path checksum; do
  [[ "$path" == /download/* && "$archive" == *.zip && "$archive" != */* ]] || exit 1
  enabled+=("${archive%_*}")
  if ! echo "$checksum  $archive" | sha1sum --check --status 2>/dev/null; then
    echo "Installing $archive"
    curl --fail --silent --show-error --location --retry 3 --proto '=https' \
      --get --data-urlencode username@/account/username --data-urlencode token@/account/token \
      "https://mods.factorio.com$path" --output "$archive.part"
    echo "$checksum  $archive.part" | sha1sum --check
    mv "$archive.part" "$archive"
  fi
done < /setup/mods.lock

# Factorio otherwise selects the newest installed version, even after a rollback.
shopt -s nullglob
for archive in *.zip; do
  if ! grep -qF "$archive|" /setup/mods.lock; then
    mkdir -p /factorio/old-mods
    mv -- "$archive" /factorio/old-mods/
  fi
done
jq -n --args '{mods: [$ARGS.positional[] | {name: ., enabled: true}]}' "${enabled[@]}" > mod-list.json

jq --rawfile password /account/game_password '
  .name = "Homelab Krastorio 2" |
  .description = "Krastorio 2" |
  .visibility = {public: false, lan: true} |
  .game_password = $password |
  .require_user_verification = true |
  .autosave_interval = 5 |
  .autosave_slots = 20 |
  .auto_pause = true
' /opt/factorio/data/server-settings.example.json > /factorio/config/server-settings.json
cp /account/rconpw /factorio/config/rconpw
cp /setup/server-whitelist.json /setup/server-adminlist.json /factorio/config/
