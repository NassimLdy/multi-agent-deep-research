#!/bin/bash
# Self-renewing Ollama server on an OzSTAR GPU node. Submit ONCE from the project dir: sbatch ollama_serve.sbatch
# The server URL is written to ollama_url.txt (read by llm.py). Cancel everything with: scancel --name=ollama
#SBATCH --job-name=ollama
#SBATCH --account=oz522
#SBATCH --partition=milan-gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --signal=B:USR1@600
#SBATCH --output=/fred/oz522/projects/se-3/logs/ollama/ollama_%j.log   # folder must exist: mkdir -p logs/ollama

PROJECT_DIR=/fred/oz522/projects/se-3
OLLAMA_DIR=$PROJECT_DIR/ollama
URL_FILE=$PROJECT_DIR/ollama_url.txt
STOP_AFTER=$(TZ=Australia/Melbourne date -d "2026-10-29 17:00" +%s)   # no resubmit after this (Melbourne time)

export PATH=$OLLAMA_DIR/bin:$PATH
export OLLAMA_MODELS=$OLLAMA_DIR/models   # store models on /fred, not in $HOME
export OLLAMA_HOST=0.0.0.0:11434          # reachable from other nodes (e.g. the login node)
MODEL=${OLLAMA_MODEL:-llama3.1:8b}

# USR1 arrives 10 min before the time limit: queue the next job, wait for its server to take over, then stop.
renew() {
    if [ "$(date +%s)" -lt "$STOP_AFTER" ]; then
        echo "[renew] submitting the next job"
        touch "$PROJECT_DIR/.ollama_renew_marker"
        (cd "$PROJECT_DIR" && sbatch ollama_serve.sbatch)
        for _ in $(seq 54); do   # keep serving up to 9 min until the new server rewrites the URL file
            [ "$URL_FILE" -nt "$PROJECT_DIR/.ollama_renew_marker" ] && break
            sleep 10
        done
    else
        echo "[renew] past the stop date, not resubmitting"
    fi
    kill "$SERVER_PID" 2>/dev/null
    exit 0
}
trap renew USR1

echo "Ollama server on node: $(hostname)  ->  OLLAMA_URL=http://$(hostname):11434"
ollama serve &
SERVER_PID=$!
until curl -s localhost:11434/api/tags > /dev/null; do sleep 1; done
echo "http://$(hostname):11434" > "$URL_FILE"

# GPU nodes have no internet: only pull if the model is not already on disk
if ollama list | grep -q "^$MODEL"; then
    echo "Model $MODEL already present, skipping pull"
else
    ollama pull "$MODEL"
fi
echo "Model $MODEL ready"
wait   # returns as soon as the USR1 trap fires
