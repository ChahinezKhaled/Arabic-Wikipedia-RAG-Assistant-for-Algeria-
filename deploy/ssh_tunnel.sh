#!/bin/bash
# Open an SSH tunnel from your laptop to the backend running on a Slurm compute node.
# Usage: ./deploy/ssh_tunnel.sh <compute-node> <cluster-login-host> [local-port] [remote-port] [ssh-user]
# Example: ./deploy/ssh_tunnel.sh node042 login.hpc.example.dz 8000 8000 myuser
set -euo pipefail

NODE="${1:?compute node is required (see: scontrol show job <jobid> | grep NodeList)}"
LOGIN="${2:?cluster login host is required}"
LOCAL_PORT="${3:-8000}"
REMOTE_PORT="${4:-8000}"
SSH_USER="${5:-${USER}}"

echo "Forwarding http://localhost:${LOCAL_PORT} -> ${NODE}:${REMOTE_PORT} via ${SSH_USER}@${LOGIN}"
echo "Press Ctrl+C to close the tunnel."
exec ssh -N -L "${LOCAL_PORT}:${NODE}:${REMOTE_PORT}" "${SSH_USER}@${LOGIN}"
