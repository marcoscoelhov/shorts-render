# Tailscale Access Configuration

## Overview

The Review Hub is accessible **only** within the Tailscale tailnet. This ensures private access without exposing the service to the public internet.

## Setup

### 1. Install Tailscale on the host

```bash
curl -fsSL https://tailscale.com/install.sh | sh
```

### 2. Configure environment

Set in `.env`:
```
TAILSCALE_HOSTNAME=shorts-hub
TAILSCALE_AUTH_KEY=your_auth_key_here
```

### 3. Run setup script

```bash
./scripts/setup_tailscale.sh
```

### 4. Configure tailnet ACLs

Go to https://login.tailscale.com/admin/acls and add a rule:

```json
{
  "acls": [
    {
      "action": "accept",
      "src": ["group:shorts-reviewers"],
      "dst": ["tag:shorts-hub:8080"]
    }
  ]
}
```

## Access URLs

- Hub: `https://shorts-hub.<tailnet>.ts.net`
- API: `https://shorts-hub.<tailnet>.ts.net/api`

## Security

- Uses Tailscale Serve (not Funnel) - no public internet exposure
- App binds to localhost only (127.0.0.1:8080)
- Host firewall blocks direct external access to port 8080
- Access controlled by tailnet identity