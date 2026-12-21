# Deploying on a Slurm cluster with an SSH tunnel

These scripts are templates: edit `--partition`, `--account`, `--mem`, module loads and
`HF_HOME` for your cluster before submitting.

## 1. Prepare the repository on the cluster

```bash
git clone <your-repo> algeria-rag && cd algeria-rag
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-gpu.txt   # install the CUDA-matched torch build first
# Build the frontend once so FastAPI can serve it at "/"
(cd frontend && npm ci && npm run build)
export HF_HOME="$PWD/.cache/huggingface"       # cache for BGE-M3, reranker and Qwen2.5-7B (~20 GB)
```

## 2. Build the real index and evaluate retrieval (GPU job)

```bash
sbatch --export=ALL deploy/build_index.slurm
squeue -u "$USER"
# logs: logs/build_index-<jobid>.out ; results: backend/data/eval/results.{md,json}
```

This downloads `BAAI/bge-m3` and `BAAI/bge-reranker-v2-m3`, embeds all chunks and computes
Recall@5 / MRR for every retrieval method.

## 3. Run the backend (GPU job)

```bash
sbatch --export=ALL deploy/run_backend.slurm
squeue -u "$USER" --format="%i %T %Z"
# Find the assigned compute node:
scontrol show job <jobid> | grep -E "NodeList|JobState"
```

All three models (BGE-M3, BGE-reranker-v2-m3, Qwen2.5-7B-Instruct) are loaded at startup;
wait for the log line `RAG backend ready in REAL mode`.

## 4. Forward the port from your laptop

```bash
./deploy/ssh_tunnel.sh <compute-node> <cluster-login-host> 8000 8000 <ssh-user>
# or directly:
ssh -N -L 8000:<compute-node>:8000 <user>@<cluster-login>
```

Then open <http://localhost:8000>. For frontend hot-reload development you can instead run
`npm run dev` locally (port 5173) and expose the cluster's 8000 port as above; Vite proxies
`/api` to `http://127.0.0.1:8000`.

## Notes

- Some clusters block outbound internet on compute nodes. Download the Hugging Face models
  on the login node first (or pre-populate `HF_HOME`) and point `HF_HUB_OFFLINE=1` if needed.
- SQLite (`backend/data/chat.db`) lives on shared storage or local disk depending on your
  job; single-worker uvicorn is intentional because the LLM holds the GPU.
- For a CPU-only smoke test use `RAG_MODE=mock` (no GPU modules needed).
