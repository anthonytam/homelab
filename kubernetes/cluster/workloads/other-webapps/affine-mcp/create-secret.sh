#!/usr/bin/env bash
# Run from homelab/kubernetes in an up-to-date checkout.
set -euo pipefail
umask 077
target=cluster/workloads/other-webapps/affine-mcp/affine-mcp-configuration-secret.sops.yaml
[[ -f .sops.yaml && -d ${target%/*} && ! -e $target ]] || { echo "Check working directory and whether $target already exists." >&2; exit 1; }
read -rp 'AFFiNE service account email: ' email
read -rsp 'AFFiNE password: ' password
echo
read -rp 'Workspace ID: ' workspace
read -rsp 'MCP bearer token from password manager (64 random hex characters): ' token
echo
[[ -n $email && -n $password && -n $workspace && $token =~ ^[a-fA-F0-9]{64}$ ]] || { echo "Missing input or invalid token format." >&2; exit 1; }
encrypted=$(printf '%s\n' "AFFINE_EMAIL=$email" "AFFINE_PASSWORD=$password" "AFFINE_WORKSPACE_ID=$workspace" "AFFINE_MCP_HTTP_TOKEN=$token" |
  kubectl -n other-webapps create secret generic affine-mcp-configuration --from-env-file=/dev/stdin --dry-run=client -o yaml |
  sops encrypt --filename-override "$target" --input-type yaml --output-type yaml /dev/stdin)
set -C
printf '%s\n' "$encrypted" > "$target"
