# Benchmark Suite: .NET vs Python Chatbot Comparison

This benchmark suite compares performance and quality of two chatbot implementations for CV processing: .NET with Microsoft.Extensions.AI vs Python with LangChain.

## Structure

```
benchmarks/
├── evaluator/                   # LLM Judge Evaluator module
│   ├── config.py               # Configuration management
│   ├── http_client.py          # HTTP communication
│   ├── judge.py                # Core evaluation logic
│   ├── scoring.py              # Scoring strategies
│   └── README.md               # Detailed evaluator documentation
├── k6/                          # K6 scripts for performance testing
│   ├── smoke-test.js           # Basic functionality test
│   ├── load-test.js            # Load test
│   └── stress-test.js          # Stress test
├── quality-prompts.json        # HR prompts for quality evaluation
├── llm-judge-evaluator.py      # Legacy evaluator (deprecated - use run_evaluation.py)
├── run_evaluation.py           # New: Entry point for evaluator
├── run-benchmarks.ps1          # PowerShell script for Windows
├── run-benchmarks.sh           # Bash script for Linux/macOS
└── results/                    # Benchmark results
```

## Prerequisites

### K6 (Performance Testing)
```bash
# Windows (PowerShell)
winget install k6

# macOS
brew install k6

# Linux
sudo apt-get install k6
```

### Python Dependencies
```bash
pip install aiohttp asyncio
```

## Usage

### Windows (PowerShell)
```powershell
# Run all benchmarks
.\benchmarks\run-benchmarks.ps1 both

# Run only .NET
.\benchmarks\run-benchmarks.ps1 dotnet

# Run only Python
.\benchmarks\run-benchmarks.ps1 python
```

### Linux/macOS (Bash)
```bash
# Run all benchmarks
./benchmarks/run-benchmarks.sh both

# Run only .NET
./benchmarks/run-benchmarks.sh dotnet

# Run only Python
./benchmarks/run-benchmarks.sh python
```

### Quality Evaluation (LLM-as-a-Judge)

**Prerequisites:**

1. **Start Required Services:**
   ```bash
   # Start .NET API
   cd src/dotnet
   dotnet run
   # Default: http://localhost:5000
   
   # Start Python API (in new terminal)
   cd src/python
   python -m uvicorn langchain_api:app --port 8000
   # Default: http://localhost:8000
   ```

2. **Configure LLM Judge Provider:**

   **Option A: Using Ollama (Recommended for local setup)**
   ```bash
   # Install Ollama: https://ollama.ai/
   
   # Pull a model (if not already installed)
   ollama pull llama3:8b
   
   # Verify Ollama is running
   curl http://localhost:11434/api/tags
   
   # Run evaluation
   python benchmarks/run_evaluation.py
   ```

   **Option B: Using OpenAI**
   ```bash
   export JUDGE_PROVIDER=openai
   export OPENAI_API_KEY=your_key_here
   export OPENAI_MODEL=gpt-4o-mini  # Optional, defaults to gpt-4o-mini
   python benchmarks/run_evaluation.py
   ```

   **Option C: Using Heuristic (No LLM)**
   ```bash
   export JUDGE_PROVIDER=heuristic
   python benchmarks/run_evaluation.py
   ```

3. **Multi-Run Evaluation (Statistical Robustness):**
   ```bash
   # Run judge evaluation 5 times per prompt for statistical significance
   export JUDGE_RUNS=5
   python benchmarks/run_evaluation.py
   ```

**Environment Variables:**

| Variable | Default | Description |
|----------|---------|-------------|
| `DOTNET_URL` | `http://localhost:5000` | .NET API endpoint |
| `PYTHON_URL` | `http://localhost:8000` | Python API endpoint |
| `JUDGE_PROVIDER` | `ollama` | Judge type: `ollama`, `openai`, or `heuristic` |
| `JUDGE_RUNS` | `1` | Number of judge runs per prompt (for statistical analysis) |
| `ASK_ORDER` | `dotnet_first` | Which API gets each question first: `dotnet_first`, `python_first`, or `alternate` |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | from `config/common.yaml` | Ollama model name (e.g., `llama3:8b`) |
| `OPENAI_API_KEY` | - | OpenAI API key (required if `JUDGE_PROVIDER=openai`) |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model name |

**Call order:**

Each question is sent to one API and then to the other. With both pipelines aligned the two APIs send the same prompt, and with a local Ollama model at temperature 0 we still measured a different answer on the second call for one of the ten questions: the 0.50 point gap moved to whichever API was asked second. Run the evaluation with `ASK_ORDER=python_first` to check whether a gap follows the stack or the order, or with `ASK_ORDER=alternate` to switch on every question. The report and the JSON record who was asked first.

**Output:**
- Results saved to `benchmarks/results/`
- Markdown report: `evaluation_report.md`
- JSON data: `evaluation_results.json`
- Error logs: `benchmarks/logs/evaluation_YYYYMMDD_HHMMSS.log`

**Troubleshooting:**

- **"Ollama model must be configured"**: Set `llm_provider.model` in `config/common.yaml` or use `export OLLAMA_MODEL=llama3:8b`
- **404 from Ollama**: Ensure Ollama is running (`ollama serve`) and the model is installed (`ollama list`)
- **Connection refused**: Verify both APIs are running on the correct ports
- **All runs fail**: Check `benchmarks/logs/` for detailed error traces

See [`evaluator/README.md`](evaluator/README.md) for detailed documentation.

## Performance Tests (K6)

### Smoke Test
- **Goal**: Verify basic functionality
- **Config**: 1 user, 30 seconds
- **Metrics**: p95 < 500ms, error rate < 1%

### Load Test
- **Goal**: Performance under normal load
- **Config**: 10-20 users, 14 minutes
- **Metrics**: p95 < 1s, error rate < 5%, throughput > 10 req/s

### Stress Test
- **Goal**: Find breaking point
- **Config**: 10-100 users, 21 minutes
- **Metrics**: p95 < 2s, error rate < 10%

## Quality Evaluation (LLM-as-a-Judge)

### HR Prompts
- Senior candidate selection
- Experience and skills filtering
- Diversity analysis
- Certification evaluation

### Evaluation Criteria
1. **Accuracy**: Is the response accurate and relevant?
2. **Completeness**: Does it include all expected criteria?
3. **Clarity**: Is it clear and easy to understand?
4. **Actionability**: Does it provide actionable information?
5. **Ranking Quality**: Is the ordering logical?

### Scoring Scale
- **0-2**: Very poor
- **3-4**: Poor
- **5-6**: Acceptable
- **7-8**: Good
- **9-10**: Excellent

## Reference Results

### Quality

Measured on 2026-12-13 with `llama3:8b` on Ollama as the answering model and as the judge: 10 prompts, 3 judge runs per prompt, temperature 0.

| `vector_storage.type` | `ASK_ORDER` | .NET | Python | Ties | Same candidate | Same answer text | Report |
|---|---|---|---|---|---|---|---|
| `native` | `dotnet_first` | 5.10 | 5.60 | 9 of 10 | 10 of 10 | 9 of 10 | [evaluation_report.md](results/evaluation_report.md) |
| `qdrant` | `dotnet_first` | 5.10 | 5.60 | 9 of 10 | 10 of 10 | 9 of 10 | [qdrant-dotnet-first.md](results/other-configurations/qdrant-dotnet-first.md) |
| `native` | `python_first` | 5.60 | 5.10 | 9 of 10 | 10 of 10 | 9 of 10 | [native-python-first.md](results/other-configurations/native-python-first.md) |
| `qdrant` | `python_first` | 5.60 | 5.10 | 9 of 10 | 10 of 10 | 9 of 10 | [qdrant-python-first.md](results/other-configurations/qdrant-python-first.md) |

- Both stacks pick the same candidate for every question, with the native stores and with Qdrant.
- The only question scored differently is `diversity-senior-women`, and the higher score goes to the API that is asked second (see "Call order" above).
- Four of the ten questions return "No candidates found" on both stacks, so they count as ties.

## Expected Results

### Performance
- **.NET**: Higher speed and stability
- **Python**: More flexibility in responses

## Results Interpretation

### Performance Metrics
- **p95 Latency**: Response time for 95% of requests
- **Throughput**: Requests per second
- **Error Rate**: Percentage of failed requests

### Quality Metrics
- **Average Score**: Mean score per stack
- **Win Rate**: Percentage of victories per stack
- **Judge Comments**: Detailed analysis of each response

## Customization

### Add new prompts
Edit `quality-prompts.json` to add new HR use cases.

### Modify K6 tests
Adjust scripts in `k6/` to change load configurations.

### Configure URLs
Modify URLs in `run-benchmarks.sh` according to your setup.

## Troubleshooting

### Error: "Service not running"
- Check that APIs are running
- .NET: `http://localhost:5000`
- Python: `http://localhost:8000`

### Error: "K6 not found"
- Install K6 following instructions above
- Verify it's in PATH

### Error: "Python dependencies missing"
```bash
pip install -r requirements.txt
```
