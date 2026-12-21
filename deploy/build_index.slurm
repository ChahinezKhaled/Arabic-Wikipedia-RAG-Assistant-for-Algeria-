#!/bin/bash
#SBATCH --job-name=algeria-rag-index
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --mem=48G
#SBATCH --time=03:00:00
#SBATCH --output=logs/build_index-%j.out
#SBATCH --error=logs/build_index-%j.err

# Build a real (BGE-M3) index from the corpus, then run the retrieval evaluation.
# Submit from the repository root:  sbatch deploy/build_index.slurm
# Adjust --partition / --mem / module commands to your cluster.

set -euo pipefail
mkdir -p logs

# module load python/3.11 cuda/12.1
# source .venv/bin/activate
# export HF_HOME="$PWD/.cache/huggingface"

export RAG_MODE=real
export MODEL_DEVICE="${MODEL_DEVICE:-cuda}"
export PYTHONIOENCODING=utf-8

cd "$SLURM_SUBMIT_DIR"

echo "[slurm] node=$(hostname) job=${SLURM_JOB_ID} gpu=${CUDA_VISIBLE_DEVICES:-none}"
python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')" || true

if [ ! -f backend/data/articles.json ]; then
  echo "[slurm] corpus missing, collecting from Arabic Wikipedia..."
  python backend/scripts/collect_corpus.py --max-articles 200
fi

python backend/scripts/build_index.py --mode real --index-dir backend/data/index
python backend/scripts/evaluate.py --mode real --index-dir backend/data/index --output-dir backend/data/eval

echo "[slurm] done"
