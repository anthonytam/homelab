# Bombshelter / ubuntuserver

Doco-CD discovers one Compose project per subdirectory. The local agent runs
from `/docker/doco-cd` using the shared bootstrap and this host's
`bootstrap.env` as `.env`. Use the host's age identity for its SOPS files.
Each service loads only its own encrypted environment file.

| Project | Services | Storage and networking |
| --- | --- | --- |
| infrastructure | Traefik, Newt | Traefik uses the external `homelab` network and file routes in `traefik/dynamic`. |
| monitoring | Homepage, Glances, Alloy | Homepage reaches Glances over an internal metrics network and other services on the shared bridge. Alloy publishes its collector ports from a separate bridge. |
| downloads | Gluetun, qBittorrent, Prowlarr, FlareSolverr, Radarr, Sonarr, Colonial Copy | The three VPN clients share Gluetun's network namespace. Colonial Copy has its own bridge and shares storage with the download clients. |
| unifi | UniFi Network Application, MongoDB | Only the application joins `homelab`. MongoDB is on the internal backend. |
| smart-home | Frigate, Mosquitto, Home Assistant | Frigate joins `homelab`. The other two services use host networking. |
| media | Plex, Jellyfin | Both use the NVIDIA GPU and the mounted media libraries. |

## Host dependencies

- Create the external `homelab` bridge once per host. Preserve local DNS and the
  LAN address used by the Home Assistant route. This host uses
  `172.22.0.0/16` for the bridge. Home Assistant trusts forwarding from
  `172.22.0.0/24` and localhost. Check the Traefik address if the network
  changes.
- Restore `/docker/stacks/<project>/` with original file ownership and modes.
  Configuration, database files, TLS certificates and the Alloy private
  configuration must be included in protected backups.
- Check `findmnt -M /frigate_storage` before starting Frigate. Its ext4
  recording disk mounts there via `/etc/fstab`. It is separate from the
  Frigate configuration and database under `smart-home/frigate/config`.
- Restore the `/icbm` mounts and the existing external `colonial-downloads`
  volume. Preserve the syslog socket at `/var/lib/docker-apps/dev/log`, the
  NVIDIA container runtime and `/dev/net/tun`.
- Colonial Copy uses the host-local image `local/colonial-copy:1`. Its source
  is retained at `/docker/stacks/downloads/colonial-copy`. To rebuild, use
  the original Dockerfile and worker without including runtime state.

  ```sh
  cd /docker/stacks/downloads/colonial-copy
  tar -cf - Dockerfile worker.py | docker build -t local/colonial-copy:1 -
  ```

## Recovery

Stop the affected deployment before restoring data. Keep a current backup
before reverting to a migration snapshot, since the old files do not include
subsequent writes. Do not run the original combined Compose project alongside
the managed stacks. Its container names, published ports and application
identities overlap, and the Frigate recording mount has moved.
