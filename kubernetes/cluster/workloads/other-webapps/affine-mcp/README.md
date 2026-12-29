# AFFiNE MCP

This release starts with zero replicas so the internal route can be provisioned before credentials exist. Traefik accepts HTTPS on the exact path /mcp from the existing localOnly subnet and the Codex host. Keep public proxies outside the allowlist.

1. Configure internal DNS for notes-mcp.tam.land to point to 10.200.12.0. Verify resolution on each client before supplying a token.
2. In https://notes.tam.land/admin open Accounts and select Add User. Set a unique password and invite this account only to the required workspace. Accept the invitation as the new user. Copy the ID after /workspace/ in the workspace URL.
3. Store a separate random token from openssl rand -hex 32 in your password manager.
4. From the repository's kubernetes directory run `bash cluster/workloads/other-webapps/affine-mcp/create-secret.sh`. Add affine-mcp-configuration-secret.sops.yaml to this folder's kustomization.yaml and change replicas to 1 in helm-release.yaml. Reconcile through GitOps.
5. Verify that an unauthenticated POST to https://notes-mcp.tam.land/mcp returns 401. Supply AFFINE_MCP_HTTP_TOKEN to Codex through your secret manager and run `codex mcp add affine --url https://notes-mcp.tam.land/mcp --bearer-token-env-var AFFINE_MCP_HTTP_TOKEN`. Reconnect and list a few pages to verify workspace access.

All clients share one account. The workspace ID sets a default. Account membership determines which workspaces clients can access.
