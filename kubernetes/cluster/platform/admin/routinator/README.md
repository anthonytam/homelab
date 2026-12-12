# Routinator over Headscale

One Routinator replica runs with a Tailscale userspace sidecar registered to
Headscale as `routinator-tl`. Tailnet TCP port 3323 forwards to Routinator's loopback
RTR listener. Validation downloads use the cluster's normal Internet connection.
The sidecar needs neither NET_ADMIN nor a TUN device nor Kubernetes API access.
Only the HTTP interface on port 8323 is exposed through a ClusterIP Service;
it includes the UI, API, and `/metrics`. There is no Ingress or public RTR Service.

## Enrollment secret

Before reconciling, create Secret `admin/routinator-headscale` with keys
`HEADSCALE_URL` and `HEADSCALE_TOKEN`. The token must be a Headscale pre-auth key
for a non-ephemeral node, not an API token. Generate it on the Headscale server
using `headscale preauthkeys create --user <USER_ID>` (check your server's
`--help` for version-specific options). Use your Headscale policy to authorize
the intended routers to reach this node on TCP 3323. If using tags, assign them
through the pre-auth key and configure the corresponding policy.

The enrollment Secret is stored in `headscale-secret.sops.yaml` and included in
this directory's `kustomization.yaml`. Edit it with SOPS from the repository's
`kubernetes` directory:

```sh
sops cluster/platform/admin/routinator/headscale-secret.sops.yaml
```

Commit only the encrypted file. Flux decrypts it during reconciliation. Until
the Secret exists the sidecar cannot start.

Both the validation cache (5 GiB) and Tailscale identity (1 GiB) use persistent
volumes on `proxmox-data-ssd-array`. Recreate updates prevent concurrent use of
the identity. Keep the identity volume to retain the node address across
restarts. An expired enrollment key does not require replacement on ordinary
restarts with a valid persisted node identity; identity loss or node expiry
requires a fresh enrollment key and possibly Headscale node cleanup. Restart
the deployment after changing Secret values. Changing control servers also
requires deliberately clearing/replacing the old identity volume.

## Verification

```sh
kubectl -n admin get pods,pvc -l app.kubernetes.io/instance=routinator
kubectl -n admin logs deployment/routinator -c tailscale
kubectl -n admin logs deployment/routinator -c app
kubectl -n admin exec deployment/routinator -c tailscale -- tailscale status
kubectl -n admin exec deployment/routinator -c tailscale -- tailscale ip -4
kubectl -n admin exec deployment/routinator -c tailscale -- tailscale serve status --json
kubectl -n admin port-forward service/routinator 8323:8323
```

Check `http://127.0.0.1:8323/metrics` for successful, current validation. Initial
validation may take several minutes; TCP probes check listener availability,
not VRP freshness. From an authorized router, connect to the node's tailnet IP
on TCP 3323 and confirm an RTR session and a populated VRP table. A MagicDNS
name can be used if the router supports resolving it. Confirm a disallowed
tailnet peer cannot connect under your Headscale policy. Headscale/client
compatibility and end-to-end RTR connectivity must be verified against your
actual Headscale server.

References: [Routinator installation](https://routinator.docs.nlnetlabs.nl/en/stable/installation.html),
[Tailscale container settings](https://tailscale.com/docs/features/containers/docker/docker-params),
[Headscale enrollment](https://headscale.net/stable/usage/getting-started/).
