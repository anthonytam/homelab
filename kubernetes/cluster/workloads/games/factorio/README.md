# Factorio

Connect to `10.200.12.4:34197` over UDP and sync mods when prompted.
The game is unlisted, requires a verified account and uses the existing
`game_password` in `factorio-secret.sops.yaml`. Space Age is disabled.

Edit `server-whitelist.json` to change who can join. Only `atam` is listed
in `server-adminlist.json`. Each new pod restores both lists from Git.

The first start creates `/factorio/saves/krastorio.zip` on the 20 GiB
`factorio-data` Proxmox CSI claim. Subsequent starts load the latest save.
The server keeps 20 five-minute autosaves. Flux prune is disabled on the
claim. Deleting the claim manually can delete the underlying disk.

## Mod compatibility

The Factorio 2.1 set uses these replacements for older or broken releases.

| Original | Enabled replacement |
| --- | --- |
| Bottleneck | Bottleneck Fork 2.1, alongside Bottleneck Lite |
| Even Distribution | Even Distribution (2.1 fix) to avoid the world creation crash |
| EvoGUI | DDD Evolution Indicator for evolution percentage |
| Orphan Finder | Orphan Finder (2.1) |
| Updated Construction Drones | Updated Construction Drones - Forked |

Helmod Addon Requester only supports 1.1. Helmod itself is enabled.
Squeak Through 2 excludes the original Squeak Through.
Krastorio 2 also requires Krastorio2MenuSimulations and ChangeInserterDropLane.

## Updating

Back up the save before changing versions. Set the server tag in
`kustomization.yaml`. Each line in `mods.lock` contains the Mod Portal
release's `file_name|download_url|sha1`, from
`https://mods.factorio.com/api/mods/<mod-name>/full`. Include dependencies.
The init container checks the cached archives, downloads missing or changed
files and moves unlisted ZIPs to `/factorio/old-mods`. A failed download or
checksum stops startup before the world is opened.
