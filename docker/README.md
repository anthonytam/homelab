# Standalone Docker hosts

Each host runs one Doco-CD agent. It polls the public homelab repository on
`main` every five minutes. The host's settings select
`docker/sites/<site>/<host>/.doco-cd.yaml`. Each YAML document in that file
declares one Compose project with a repository-relative `working_dir`.
Hosts can also opt into discovery of stacks under their own directory. Other hosts and Kubernetes use separate paths.

## Filesystem standard

| Location | Contents |
| --- | --- |
| Git, `docker/sites/<site>/<host>/<stack>/` | Compose definition and non-secret static configuration |
| `/docker/doco-cd/` | Host bootstrap Compose file and local `.env` selecting the site and host |
| `/docker/doco-cd/data/` | Agent state and managed checkouts |
| `/docker/stacks/<stack>/config/` | Application-managed settings |
| `/docker/stacks/<stack>/data/` | Persistent application data, or a descriptive directory such as `assets/` |
| `/docker/stacks/<stack>/secrets/` | Optional host-only secrets, with permissions limited to their consumers |

Keep the host tree separate from the Git checkout. A typical host looks like this.

```text
/docker/
├── doco-cd/
│   ├── docker-compose.yaml
│   ├── .env
│   ├── secrets/age.key
│   └── data/
└── stacks/
    └── netbootxyz/
        ├── config/
        └── assets/
```

If `/docker` is a separate filesystem, ensure it mounts before Docker starts.
Use absolute bind mounts for writable files. [Doco-CD replaces its checkout on deployment](https://doco.cd/latest/Getting-Started/).
Keep backups of application state separately from Git. Use the same paths on each
host, with unique stack names per host. Leave Docker Engine's own storage alone.

## Host keys

Both hosts use the same bootstrap Compose file. Before first start or upgrading
an existing bootstrap, put the matching private key at
`/docker/doco-cd/secrets/age.key` (root-owned, mode 0600). Compare the output of
`sudo age-keygen -y /docker/doco-cd/secrets/age.key` with the host recipient in
`docker/.sops.yaml`. Protect backups of the key and agent data.

For a new host, use age 1.3 or later and register only the public recipient.

```sh
sudo install -d -m 0700 /docker/doco-cd/secrets
sudo age-keygen -pq -o /docker/doco-cd/secrets/age.key
sudo age-keygen -y /docker/doco-cd/secrets/age.key
```

For rotation, generate a separate file first. Retain the old key until existing
secrets have been migrated and verified. Recreate the agent after key replacement.

## First install on tam-land / dockerhost01

Run on the Docker host after the definitions are on GitHub's `main` branch.
Install Docker Engine, the Compose plugin and curl first. No local clone is needed.
The agent has Docker socket access. Protect changes to the deployment branch
as privileged host changes. No inbound port is needed for the agent.

If replacing a running instance, first inspect its actual mounts with
`docker inspect netbootxyz --format '{{json .Mounts}}'`. Back up the data,
stop the old stack, and copy the contents of the old config and assets
directories into the matching directories below, preserving ownership and
permissions. Retire the old container and disable its previous launcher before
starting the agent. Keep the original data until the migration is verified.

```sh
sudo install -d -m 0755 /docker/doco-cd /docker/doco-cd/data \
  /docker/stacks/netbootxyz/config /docker/stacks/netbootxyz/assets
cd /docker/doco-cd
sudo curl -fsSL https://raw.githubusercontent.com/anthonytam/homelab/main/docker/bootstrap/docker-compose.yaml \
  -o docker-compose.yaml
printf '%s\n' SITE=tam-land DOCKER_HOST_NAME=dockerhost01 | sudo tee /docker/doco-cd/.env
```

Complete any data copy before the next step. Check that TCP 80 and 3000 and
UDP 69 are free. The application publishes these ports on all interfaces.
Limit access to trusted boot networks and keep the admin UI on TCP 3000 private.

```sh
cd /docker/doco-cd
sudo docker compose config --quiet && sudo docker compose up -d
sudo docker compose logs --tail=100 doco-cd

# After the first successful deployment
sudo docker inspect netbootxyz --format '{{.Config.Image}} {{.State.Status}}'
```

After the first successful poll, verify the UI at
`http://dockerhost01:3000`, the asset server on port 80 and a PXE boot from
the intended network. DHCP settings are managed separately.

## First install on oracle / edgin-tam-land

After these files reach GitHub's main branch, run the following on the host
with Docker Compose, curl and age installed. Keep the existing private key at
`/docker/doco-cd/secrets/age.key` with root ownership and mode 0600. The key
and the agent's data directory can expose secrets. Protect their backups.

```sh
(
  set -eu
  sudo install -d -m 0700 /docker/doco-cd/secrets /docker/doco-cd/data
  cd /docker/doco-cd
  base=https://raw.githubusercontent.com/anthonytam/homelab/main/docker
  sudo curl -fsSL "$base/bootstrap/docker-compose.yaml" -o docker-compose.yaml
  sudo curl -fsSL "$base/sites/oracle/edgin-tam-land/bootstrap.env" -o .env
  sudo docker compose config --quiet
  sudo docker compose up -d
  sudo docker compose logs --tail=100 doco-cd
)
```

This host discovers projects in subdirectories of
`docker/sites/oracle/edgin-tam-land/`. Adding a stack's `docker-compose.yaml`
there enables deployment. Removing the directory does not stop the stack.

### Editing encrypted files

Run SOPS from `docker/` so it finds `.sops.yaml`. Keep secrets in a separate
`secrets.sops.env` referenced by the stack's `env_file`. The rule also covers
`.sops.yaml` and `.sops.json` files under this host. Only the supplied host
recipient can decrypt. Back up the private key securely. To edit existing
files on a workstation, add a separate administrator recipient and run
`sops updatekeys` on each file where the original key is available.

```sh
cd docker
sops edit sites/oracle/edgin-tam-land/STACK/secrets.sops.env
```

Replace `STACK` with the project directory. Check the staged diff for plaintext
before committing. Never commit the private key or a decrypted file.

## Rollouts

- For hosts with explicit project lists, add a stack by creating its directory with `docker-compose.yaml` and appending a YAML document separated
  by `---` to the host's `.doco-cd.yaml`. Set a unique `name` and `working_dir`.
  For a new host, create its own file and change both identity values at install.
- Renovate tracks stack images under `docker/sites/`. Check the agent logs and
  running image after a merge. Revert a bad update in Git and check data
  compatibility before downgrading.
- Renovate also proposes bootstrap updates for manual review. To apply one,
  download the new Compose file to a temporary path, review it and replace
  `/docker/doco-cd/docker-compose.yaml`. Preserve the host's `.env` and repeat
  the validation and startup commands in that directory.
