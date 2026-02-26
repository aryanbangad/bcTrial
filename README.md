# 🧬 Drug-Disease GraphRAG Pipeline

A hands-on introductory project for learning **BioCypher** (knowledge graph construction) and **BioChatter** (conversational AI for knowledge graphs). Ask natural-language questions about drug–disease relationships and get answers grounded in your graph — all running locally via Docker.

---

## What You'll Learn

| Technology | Role in This Project |
|---|---|
| **[BioCypher](https://biocypher.org)** | Builds the knowledge graph from CSV data, validates it against a biomedical ontology, and generates a `schema_info` node that describes the graph structure |
| **[BioChatter](https://biochatter.org)** | Reads the schema_info node, then uses an LLM to translate your natural-language questions into Cypher queries and run them against the graph |
| **[Neo4j](https://neo4j.com)** | Graph database that stores Drug/Disease nodes and TREATS relationships |
| **[Ollama](https://ollama.com)** | Runs the Llama 3.1 language model locally on your machine (zero API cost) |
| **Docker Compose** | Orchestrates everything with a single command |

---

## How It Works

```
raw_data.csv
     │
     ▼
 adapter.py ──── BioCypher ──── schema_config.yaml
     │                │
     │           validates against
     │           biolink ontology
     │                │
     ▼                ▼
   Neo4j  ◄──── Drug, Disease, TREATS, Schema_info
     │
     ▼
 BioChatter Light (web UI)
     │
     ▼
 Ollama / Llama 3.1  ──── generates Cypher queries
```

1. **`adapter.py`** reads `raw_data.csv` and feeds drug/disease data through **BioCypher**, which validates it against the [Biolink Model](https://biolink.github.io/biolink-model/) ontology
2. BioCypher generates a **`Schema_info` node** containing metadata about what's in the graph (entity types, properties, relationships, directionality)
3. All data + the Schema_info node are uploaded to **Neo4j**
4. **BioChatter Light** connects to Neo4j, reads the Schema_info node, and uses it to help **Llama 3.1** generate accurate Cypher queries from your questions

---

## Prerequisites

You need two things installed on your machine:

### 1. Docker Desktop

Download and install from [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/).

Verify it's working:
```bash
docker --version
docker compose version
```

### 2. Ollama

Install via Homebrew (macOS):
```bash
brew install ollama
```
Or download from [ollama.com/download](https://ollama.com/download) for any OS.

---

## Step-by-Step Setup

### Step 1 — Clone the repository

```bash
git clone https://github.com/<your-org>/drug-disease-graphrag.git
cd drug-disease-graphrag
```

### Step 2 — Pull the Llama 3.1 model

This downloads ~4.9 GB to your machine (one-time):

```bash
ollama pull llama3.1
```

### Step 3 — Start Ollama

Open a **separate terminal** and keep this running:

```bash
ollama serve
```

> **Tip:** On macOS, if you installed Ollama as an app, simply open Ollama from your Applications folder — it starts the server automatically.

### Step 4 — Start the stack

Back in your project directory:

```bash
docker compose up -d --build
```

This spins up three containers:

| Container | What it does | When it's done |
|-----------|-------------|----------------|
| `drug-disease-neo4j` | Starts Neo4j database | Stays running |
| `drug-disease-import` | Runs `adapter.py` to ingest data + schema info | Exits after upload |
| `drug-disease-chat` | Launches BioChatter Light web UI | Stays running |

Wait about 30 seconds, then verify everything started:

```bash
docker compose ps
```

You should see `neo4j` and `app` running, with `import` exited (code 0).

Check the import logs to confirm data was loaded:

```bash
docker compose logs import
```

Look for:
```
[✓] Upload complete — all nodes, edges, and schema info are in Neo4j.
```

### Step 5 — Open the chatbot

Open your browser and go to:

### 👉 **[http://localhost:8501](http://localhost:8501)**

You should see the BioChatter Light interface with a **Knowledge Graph** tab.

### Step 6 — Ask questions

In the Knowledge Graph tab, type a question and press Enter. Examples:

| Question | What it tests |
|----------|---------------|
| *What drugs treat Type 2 Diabetes?* | Basic entity lookup |
| *How does Aspirin work?* | Property retrieval (mechanism) |
| *List all drugs and their diseases* | Full graph traversal |
| *What is the mechanism of Keytruda?* | Specific property query |

BioChatter will:
1. Use Llama 3.1 to select relevant entities from the schema
2. Generate a Cypher query
3. Run it against Neo4j
4. Display the results

### Step 7 — Explore the graph directly (optional)

Open **[http://localhost:7474](http://localhost:7474)** for the Neo4j Browser.

- Click **Connect** (username: `neo4j`, password: `password`)
- Run this query to see the full graph:

```cypher
MATCH (n)-[r]->(m) RETURN n, r, m
```

---

## Stopping and Restarting

```bash
# Stop all containers (data is preserved)
docker compose down

# Restart later
docker compose up -d

# Full reset (wipes database, re-imports data)
docker compose down -v
docker compose up -d --build
```

---

## Using Your Own Data

1. Edit `raw_data.csv` — keep the columns: `drug_name`, `disease_name`, `mechanism`
2. If you add new entity types, update `schema_config.yaml` to match
3. Rebuild:

```bash
docker compose down -v
docker compose up -d --build
```

---

## Using a Different LLM

Edit `docker-compose.yml` and change the `OLLAMA_MODEL` variable:

```yaml
- OLLAMA_MODEL=mistral       # or gemma2, codellama, etc.
```

Then pull and restart:

```bash
ollama pull mistral
docker compose restart app
```

Browse all available models at [ollama.com/library](https://ollama.com/library).

---

## Project Structure

```
.
├── docker-compose.yml     ← Orchestrates Neo4j + import + BioChatter Light
├── Dockerfile.import      ← Container image for data ingestion
├── adapter.py             ← BioCypher adapter: CSV → Neo4j + Schema_info
├── schema_config.yaml     ← BioCypher schema (maps data to biolink ontology)
├── raw_data.csv           ← Sample dataset (5 drug-disease pairs)
├── requirements.txt       ← Python deps for standalone adapter.py usage
├── .env.example           ← Environment variable template
├── .gitignore             ← Git exclusions
└── README.md              ← This file
```

---

## Data Schema

```mermaid
graph LR
    Drug["🔵 Drug<br/><small>id, name</small>"]
    Disease["🟠 Disease<br/><small>id, name</small>"]
    SchemaInfo["⚙️ Schema_info<br/><small>schema_info (JSON)</small>"]
    Drug -- "TREATS<br/><small>mechanism</small>" --> Disease
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `docker: command not found` | Install [Docker Desktop](https://www.docker.com/products/docker-desktop/). On macOS, if installed but not on PATH: `sudo ln -sf /Applications/Docker.app/Contents/Resources/bin/docker /usr/local/bin/docker` |
| `ollama: command not found` | Install Ollama: `brew install ollama` or download from [ollama.com](https://ollama.com/download) |
| BioChatter shows "Could not connect" | Make sure `ollama serve` is running in another terminal |
| Neo4j import fails | Run `docker compose logs import` to see the error |
| "Schema configuration not loaded" | The `Schema_info` node may be missing. Run `docker compose down -v && docker compose up -d --build` |
| Port 7474 or 7687 already in use | Stop any existing Neo4j instance, or edit ports in `docker-compose.yml` |
| Want to start completely fresh | `docker compose down -v && docker compose up -d --build` |

---

## Further Reading

- **BioCypher docs:** [biocypher.org](https://biocypher.org)
- **BioChatter docs:** [biochatter.org](https://biochatter.org)
- **POLE demo** (BioChatter's reference project): [github.com/biocypher/pole](https://github.com/biocypher/pole)
- **Biolink Model:** [biolink.github.io/biolink-model](https://biolink.github.io/biolink-model/)

---

## License

MIT
