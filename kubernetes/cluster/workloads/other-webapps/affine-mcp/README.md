# AFFiNE MCP

One replica serves Streamable HTTP. Traefik accepts HTTPS on the exact path /mcp from the existing localOnly subnet and the Codex host. Keep public proxies outside the allowlist.

1. Configure internal DNS for notes-mcp.tam.land to point to 10.200.12.0. Verify resolution on each client before supplying a token.
2. In https://notes.tam.land/admin open Accounts and select Add User. Set a unique password and invite this account only to the required workspace. Accept the invitation as the new user. Copy the ID after /workspace/ in the workspace URL.
3. Store a separate random token from openssl rand -hex 32 in your password manager.
4. Keep AFFINE_EMAIL, AFFINE_PASSWORD, AFFINE_WORKSPACE_ID and AFFINE_MCP_HTTP_TOKEN in the SOPS-encrypted affine-mcp-configuration-secret.sops.yaml. After Flux applies credential changes, restart the deployment so it picks up the new environment.
5. Verify that an unauthenticated POST to https://notes-mcp.tam.land/mcp returns 401. Supply AFFINE_MCP_HTTP_TOKEN to Codex through your secret manager and run `codex mcp add affine --url https://notes-mcp.tam.land/mcp --bearer-token-env-var AFFINE_MCP_HTTP_TOKEN`. Reconnect and list a few pages to verify workspace access.

The `authoring` profile is restricted by `AFFINE_ALLOWED_TOOLS` to the 15 tools in `essentials` plus `list_workspaces`. For a named workspace, resolve its ID with `list_workspaces` and pass `workspaceId` through search, preview and edit calls. All clients share one account. The workspace ID sets a default. Account membership determines which workspaces clients can access.

## ChatGPT private access

The dedicated OpenAI tunnel client connects outbound to OpenAI and forwards MCP calls to the in-cluster Service. It has no Service or ingress of its own. The pod uses the existing MCP bearer token and has no AFFiNE account password. Its health listener is internal to the cluster.

Use a dedicated [OpenAI tunnel](https://platform.openai.com/settings/organization/tunnels) associated only with the intended workspace. Keep the runtime key scoped to Tunnels Read and Use. Store CONTROL_PLANE_TUNNEL_ID and CONTROL_PLANE_API_KEY in a separate SOPS-encrypted Secret named affine-mcp-tunnel. Include tunnel-secret.sops.yaml in kustomization.yaml before setting the tunnel deployment to one replica.

After rollout, check that the client reports MCP initialization and successful control-plane polling. In ChatGPT web, add a custom MCP server using the tunnel and select no additional authentication. The client supplies the bearer header. Everyone granted access to this connection shares the service account's permissions across its workspaces. Keep the plugin private unless that access is intended.

Restart affine-mcp-tunnel after rotating either secret. When rotating the MCP bearer token also restart affine-mcp. See the [OpenAI tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels).
