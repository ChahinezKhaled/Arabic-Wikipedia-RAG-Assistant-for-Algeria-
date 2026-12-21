#!/bin/bash
#SBATCH --job-name=algeria-rag-api
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --output=logs/backend-%j.out
#SBATCH --error=logs/backend-%j.err

# Serve the FastAPI backend (API + built React frontend) on a compute node.
# Submit from the repository root:  sbatch deploy/run_backend.slurm
# Then open an SSH tunnel from your laptop (see deploy/README.md):
#   ssh -N -L 8000:<compute-node>:8000 <user>@<cluster-login>
# and visit http://localhost:8000

set -euo pipefail
mkdir -p logs

# module load python/3.11 cuda/12.1
# source .venv/bin/activate
# export HF_HOME="$PWD/.cache/huggingface"

export RAG_MODE=real
export MODEL_DEVICE="${MODEL_DEVICE:-cuda}"
export PYTHONIOENCODING=utf-8

cd "$SLURM_SUBMIT_DIR"

if [ ! -f backend/data/index/manifest.json ]; then
  echo "[slurm] index missing - build it first with: sbatch deploy/build_index.slurm" >&2
  exit 1
fi

if [ ! -d frontend/dist ]; then
  echo "[slurm] frontend/dist missing - run 'npm ci && npm run build' in frontend/ first" >&2
  exit 1
fi

echo "[slurm] node=$(hostname) job=${SLURM_JOB_ID}"
echo "[slurm] tunnel: ssh -N -L 8000:$(hostname):8000 <user>@<cluster-login>"

cd backend
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
