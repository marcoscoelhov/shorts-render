#!/bin/bash
# Tailscale setup script for Shorts Generator
# Run this on the host machine (not inside containers)

set -e

HOSTNAME="${TAILSCALE_HOSTNAME:-shorts-hub}"
AUTH_KEY="${TAILSCALE_AUTH_KEY:-}"

echo "Setting up Tailscale for Shorts Generator..."
echo "Hostname: $HOSTNAME"

# Check if tailscale is installed
if ! command -v tailscale &> /dev/null; then
    echo "Installing Tailscale..."
    curl -fsSL https://tailscale.com/install.sh | sh
fi

# Start tailscale if not running
if ! tailscale status &> /dev/null; then
    echo "Starting Tailscale..."

    if [ -n "$AUTH_KEY" ]; then
        # Use auth key for non-interactive setup
        sudo tailscale up --authkey="$AUTH_KEY" --hostname="$HOSTNAME" --advertise-tags=tag:shorts-hub
    else
        # Interactive login
        sudo tailscale up --hostname="$HOSTNAME"
    fi
fi

echo "Tailscale is running"

# Enable Tailscale serve to expose the hub
echo "Configuring Tailscale Serve..."
sudo tailscale serve --bg 8080

echo ""
echo "Tailscale setup complete!"
echo "Your hub will be accessible at: https://$HOSTNAME.<your-tailnet>.ts.net"
echo ""
echo "To configure tailnet grants, go to: https://login.tailscale.com/admin/acls"
echo "Add a rule to allow 'group:shorts-reviewers' access to the host."