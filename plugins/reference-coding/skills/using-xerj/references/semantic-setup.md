# Semantic setup: the node on inference.lab

The lexical node in [setup.md](setup.md) runs anywhere. This file is the operator's own
setup: one xerj node on `inference.lab`, next to the embedding and rerank services there,
searched and fed from the research machine, where `.code-references/` stays. Its values are
this setup's, not defaults to copy elsewhere. Set up on 2026-12-07 with xerj v1.0.0-rc.105.

Source citations are paths in the xerj repository at commit `6dc137b` (2026-12-05), which
matches rc.105 for everything cited here.

## Where everything is

| What | Where |
|---|---|
| Node | `inference.lab` (192.168.100.50, Ubuntu 24.04, 157 GB RAM, 16 cores), user `research`, reached with `ssh inference.lab` |
| Binary | `~/.local/bin/xerj` on both machines, the same version on both |
| Node config | `inference.lab:~/.xerj/node/xerj.toml` |
| Data directory | `inference.lab:~/.xerj/node` (about 10 GB) |
| Service | `inference.lab:~/.config/systemd/user/xerj.service`, from `xerj service install`; lingering is on, so it starts at boot |
| Memory backstop | `inference.lab:~/.config/systemd/user/xerj.service.d/memory.conf`: `MemoryMax=72G` |
| Listeners | `192.168.100.50:9200` (Elasticsearch API), `:9201` (native REST), `:9202` (gRPC) |
| Embeddings | `http://inference.lab:8080/v1/embeddings` (llama-swap), model `qwen3-embed-0.6b` (Qwen/Qwen3-Embedding-0.6B on vLLM), 1024 dimensions |
| Rerank | `http://inference.lab:8080/v1/rerank`, Cohere API format, model `rerank-v3.5`: a name llama-swap gives Qwen3-Reranker-4B for xerj |
| llama-swap config | `inference.lab:/etc/ultralab/inference/llama-swap.d/` (the operator's; read, never edit): `models-qwen3.yaml` defines the models, `profiles.yaml` the GPU splits, `routing.yaml` which may share the GPU |
| API key | the node's `admin.key`; on the research machine a copy at `~/.xerj/inference.admin.key` (mode 600) |
| Client settings | research machine, end of `~/.zshrc` and `~/.bashrc`: `XERJ_URL`, `XERJ_API_KEY`, `XERJ_AUTH`, `XERJ_DISABLE_FEEDBACK` |

`inference.lab:~/.xerj/node/xerj.toml`:

```toml
[embedding]
mode = "proxy"
default_endpoint = "http://inference.lab:8080/v1/embeddings"
default_model = "qwen3-embed-0.6b"
batch_size = 64
timeout_ms = 30000

[rerank.cohere]
api_key = "<the key the rerank endpoint expects>"
endpoint = "http://inference.lab:8080/v1/rerank"

[server]
# Reachable from the research machine over the LAN. TLS is off: requests carry the API key in
# clear text on the home LAN, which the threat model accepts.
bind_address = "192.168.100.50"
allow_insecure_network_bind = true

[limits]
max_process_memory_mb = 65536
```

Research machine, `~/.zshrc` and `~/.bashrc`:

```bash
export XERJ_URL=http://inference.lab:9200
export XERJ_API_KEY="$(cat ~/.xerj/inference.admin.key)"
export XERJ_AUTH="ApiKey $XERJ_API_KEY"
export XERJ_DISABLE_FEEDBACK=true
```

How each client finds the node:

| Client | Reads |
|---|---|
| `xerj search`, `def` | `XERJ_URL`, `XERJ_API_KEY` |
| `xerj mcp` | `XERJ_URL`, `XERJ_AUTH` (the whole header, `ApiKey <key>`) (`engine/crates/xerj-mcp/src/lib.rs:73-92`) |
| `xerj autoindex` | `--url` only, never `XERJ_URL` (`engine/crates/xerj-autoindex/src/cli.rs:391-392`); `XERJ_API_KEY` |
| Claude Code | the project's tracked `.mcp.json` runs `xerj mcp` with no `env`: the server inherits `XERJ_URL` and `XERJ_AUTH` from the shell Claude Code was started from |
| Antigravity | `~/.gemini/config/mcp_config.json`, `mcpServers.xerj.env`: the three variables written out, plus `disabledTools` |
| Codex | no xerj MCP server registered |
| OpenCode | once `install_xerj.sh` has run: the global `opencode.json(c)`, `mcp.servers.xerj.environment`: the three variables written out (its background service does not inherit the shell), plus deny rules in `permissions` |

No client ever starts a node at a non-loopback URL (`docs/LOCAL_NODE.md`). The research
machine has no xerj service. Its old data directory is kept at `~/.xerj/node.local-backup`
until the operator deletes it.

## Status and diagnostics

From the research machine:

| Question | Command |
|---|---|
| Is the service running? | `ssh inference.lab systemctl --user status xerj` |
| Start, stop, restart | `ssh inference.lab systemctl --user start xerj` (or `stop`, `restart`) |
| Log | `ssh inference.lab journalctl --user -u xerj -n 100 --no-pager -o cat` |
| Does it answer? | `curl -s -H "Authorization: $XERJ_AUTH" $XERJ_URL/_cluster/health` (`red` while any index is failed) |
| Which indices failed to open, and why | `curl -s -H "Authorization: $XERJ_AUTH" $XERJ_URL/_cluster/indices/failed` |
| What it holds, largest first | `curl -s -H "Authorization: $XERJ_AUTH" "$XERJ_URL/_cat/indices?h=index,docs.count,store.size&bytes=b" \| sort -k3 -rn` (xerj ignores `s=`) |
| Memory | `ssh inference.lab 'grep -E "VmRSS\|VmHWM\|RssAnon\|RssFile" /proc/$(systemctl --user show -p MainPID --value xerj)/status'` |
| Is the embedding service up? | `curl -s inference.lab:8080/running` lists the loaded models; `curl -s inference.lab:8080/logs \| tail` |
| A search end to end (words only, no embedding call) | `xerj search --prefix refs add_venue` |

`xerj service status` on `inference.lab` prints `url https://localhost:9200 (not answering)`:
it probes loopback, where this node does not listen. Use `_cluster/health` above.

The embedding service on `inference.lab` runs on the GPU. After an unattended NVIDIA
driver upgrade (2026-12-05, 580.178 to 580.196) its log showed
`Failed to initialize NVML: Driver/library version mismatch` and every embedding request
returned HTTP 500 (`upstream command exited prematurely`) until `inference.lab` rebooted.
Keyword searches keep working without it; semantic and hybrid searches and indexing do not.

## How it was set up

1. On `inference.lab`, install xerj with xerj's own installer, as `install_xerj.sh` does:
   `curl -fsSL https://xerj.org/get -o /tmp/xerj-get && XERJ_INSTALL_DIR=$HOME/.local/bin sh /tmp/xerj-get`.
   Add `export XERJ_DISABLE_FEEDBACK=true` to its `~/.bashrc` and `~/.zshrc`.
2. Stop the old node on the research machine (`systemctl --user stop xerj`) and copy its
   data directory, embeddings included, so nothing is embedded again:
   `rsync -a --exclude node.lock --exclude node.lock.pid --exclude node.launch.json --exclude owner-claim.txt --exclude crash.log --exclude node.log --exclude '_trash/*' ~/.xerj/node/ inference.lab:.xerj/node/`
   (10 GB in 4.5 minutes, about 38 MB/s).
3. Write `xerj.toml` as above. Keep the embedding endpoint string exactly as the indices
   were built with: xerj records an identity of the embedding configuration in each index's
   `embedding_execution.json`, and the endpoint is part of it. Changing
   `http://inference.lab:8080` to `http://127.0.0.1:8080` made every vector index fail to
   open ("holds vectors produced by embedding backend "proxy" but this server resolves ...
   to backend "proxy""). `inference.lab` resolves its own name to its LAN address, so the
   same string works on both machines.
4. `xerj service install --config $HOME/.xerj/node/xerj.toml --port 9200 --data-dir $HOME/.xerj/node`,
   then write `memory.conf`, `systemctl --user daemon-reload` and `systemctl --user restart xerj`.
   The installer's own readiness check probes loopback and reports "not answering after 120 s";
   that is expected here.
5. On the research machine: copy `admin.key` to `~/.xerj/inference.admin.key` (mode 600), add
   the four exports above to `~/.zshrc` and `~/.bashrc`, write Antigravity's `env`, and check
   that the Claude Code deny rules for `mcp__xerj__xerj_field_report`,
   `mcp__xerj__xerj_corpus_feedback` and `Bash(xerj feedback:*)` are in `~/.claude/settings.json`
   ([setup.md](setup.md), "Field reports").
6. Remove the research machine's service with `xerj service uninstall` (it keeps the data
   directory), delete its `xerj.service.d/memory.conf`, and move `~/.xerj/by-port/9200` and
   `9200.data-dir` (the records a loopback client uses to start a stopped node) to
   `~/.xerj/retired/`.
7. Restart the agents so their `xerj mcp` servers start with the new environment.

## Memory

- **The cap.** `max_process_memory_mb = 65536` gives the node 64 GiB. xerj sizes its caches
  and write buffers from this cap: memtables get 25% and segment caches 20%. It refuses writes
  (HTTP 429) at 95% of it and searches only at the hard limit
  (`engine/crates/xerj-engine/src/governor.rs:812-855, 1851-1880`). Without the setting, the
  cap on a machine with 64 to 128 GiB of RAM would be 16 GiB (`governor.rs:2333-2346`). On the
  research machine the automatic 8 GiB cap kept refusing writes during indexing.
  `MemoryMax=72G` is only a backstop above it, so that the node's own limits act first.
- **What it uses.** Measured on 2026-12-07, right after start, before any semantic query:
  12 GB resident, of which 3 GB heap (`RssAnon`) and 9 GB memory-mapped index files
  (`RssFile`, page cache the kernel can reclaim). The source keeps vector graphs in memory
  ("Graph is entirely in-memory", `engine/crates/xerj-vector/src/hnsw.rs:13-16`); what a
  semantic query adds on top is not measured yet. On the research machine the old node
  peaked at 27.5 GB while indexing.
- **Vectors cost about 4 KB a passage** (1024 dimensions × 4 bytes). The `refs` indices hold
  1.53M passages, about 6.3 GB of vectors.
- **Settings that do not shrink vectors:** `XERJ_STORE_SEMANTIC_VECTORS` only strips vectors
  of the built-in lexical embedder, never proxy ones
  (`engine/crates/xerj-engine/src/stored_codec/derived_vectors.rs:15-19`). The HNSW keys and
  `default_quantization` in `engine/xerj.default.toml:361-401` are not wired; `int8` field
  options buy precision, not memory. The proxy request sends only `input` and `model`
  (`engine/crates/xerj-ai/src/embed.rs:104-107`), so dimensions cannot be truncated: fewer
  need a model that returns them, and a full re-index.
- **What reduces it:** fewer passages. Keep `--plan skip-data` (the skill's "Indexing");
  keep test data, translations, cassettes and lock files out (`.code-references/.xerjignore`);
  put one clone's bulk in its manifest `exclude`; index a large, rarely cited clone with
  `--no-semantic` in a run of its own, or remove it.

An index whose name is not `refs-<group>-<repo>-docs` for a clone in `manifest.toml` is a
leftover: a data file indexed before `--plan skip-data`, or a folder no longer in the
manifest. Delete it with `curl -X DELETE -H "Authorization: $XERJ_AUTH" $XERJ_URL/<index>`, after the
operator agreed.

## The models

llama-swap loads models on request and swaps them on the one GPU. The operator starts a
profile, which pins each model name to a GPU share. For xerj, the `embed-rerank` profile:
`qwen3-embed-0.6b` at 10% of the GPU and `qwen3-rerank-4b` (also answering to `rerank-v3.5`)
at 85%. `embed-rerank-30` is the same pair at 30% and 65%. `curl -s inference.lab:8080/running`
shows what is loaded. Agents never start, stop or swap models: indexing, semantic and hybrid
searches, and reranking call these models, so they wait until the operator says the models run.

Every model a profile pins needs `useModelName: <the name vLLM serves>` in its llama-swap
entry. Without it llama-swap forwards the pinned variant's ID (`qwen3-embed-0.6b-gpu95`) as the
model name, and vLLM answers 404 "The model ... does not exist" (seen 2026-12-07, fixed by adding
`useModelName` to the `qwen3-embed-0.6b` and `qwen3-rerank-4b` base entries).

The node refuses any document over 8 MiB (`MAX_INDEXED_DOCUMENT_BYTES` in `xerj-common`, a
constant with no setting). Vectors count toward it, so source files near 1 MB or larger are
"set aside" during indexing and are not searchable; grep still finds them. Accepted.

## Indexing on this setup

What a full run of `.code-references/` looked like on 2026-12-07 (llama-swap profile
`embed-only`, `--workers 4`, default `--bulk-mb 8`):

- **The GPU is the bottleneck.** It ran at about 88% utilization with 23 of 24.5 GB in use,
  while `inference.lab`'s CPU load stayed near 3 of 16 cores. The xerj node logged no errors,
  retries or memory-breaker trips.
- **Single requests take minutes.** A bulk request carries about 8 MB of text and returns only
  after every passage in it is embedded. Requests of over 2 minutes are normal; autoindex
  waits up to 300 s per request.
- **vLLM caps the batch.** The embed variants start vLLM with `--max-num-seqs 8
  --max-num-batched-tokens 8192`: at most 8 passages and 8192 tokens per step.
- **llama-swap's log fills** with `handleAPIEvents sendBuffer full` and `capture id already
  exists`: its request capture and event feed cannot keep up. Harmless.
- **Memory:** the node held 17 GB resident (15 GB heap) during the run and peaked at 32.7 GB.
  After the run and a few semantic and reranked searches: 30 GB resident, 22 GB heap.
- **Result:** 2 h 11 min (7889 s) for 126,401 files: 1,490,142 records in 81 indices, 47 code
  files set aside as over the 8 MiB document limit, exit 3 (`completed-with-junk`, normal).
  The graph phase wrote 256,577 edges to `.xerj-memory-code-references-edges`.
- **llama-swap's request list can show requests running for 400+ seconds** that finished long
  ago: it drops completion events while its event buffer is full. A page reload clears them.
  xerj gives up on any embedding call after `timeout_ms` (30 s) and logs a retry, so a request
  with no retry in xerj's log is not stuck.

Not tried yet, for the next full run: raise `--max-num-batched-tokens` (for example 32768) and
`--max-num-seqs` on the embed variants in llama-swap's config (the operator's file); pass
`--bulk-mb 4` to autoindex for shorter requests at the same throughput; turn off llama-swap's
request capture for the embed models while indexing.

## Changing the embedding model

Each index records a digest of the embedding model name and endpoint string
(`engine/crates/xerj-engine/src/index.rs`, "open compares the model+endpoint digest").
Changing either, even to another name for the same weights, makes every index built before
fail to open; existing vectors are never re-embedded. On 2026-12-07 llama-swap's embedding
model was renamed from `vllm-qwen3-embedding-0.6b` to `qwen3-embed-0.6b`, and the `refs`
indices were deleted and rebuilt with the new name:

1. `xerj autoindex remove --prefix refs --url "$XERJ_URL" --yes` (indices, catalog rows and
   the resume journal), and `curl -X DELETE -H "Authorization: $XERJ_AUTH" $XERJ_URL/<index>`
   for any index left that is not `refs-`.
2. Set `default_model` in `xerj.toml`, then `ssh inference.lab systemctl --user restart xerj`.
3. With the models running, index as the skill's "Indexing" section says.

## Reranking speed

xerj sends a reranked search's whole window (20 passages, each cut to 1200 characters) to the
reranker in one request, and gives the rerank stage 10 s unless the call sets
`rerank.timeout_ms` (at most 60000; there is no node-wide setting). On 2026-12-07 the 4B
reranker ran with `--max-num-seqs 2`, scoring two passages per step: a call took 9-10 s, and
about half came back with `_rerank.reason` "deadline exceeded" (llama-swap logs 499). Raising
it to `--max-num-seqs 32` in `qwen3_rerank_args` (`llama-swap.d/models-qwen3.yaml`) brought a
call to 1.1-1.4 s. `--max-num-batched-tokens` stays 8192: a window is about 8-9k tokens, so a
call takes two steps, and the same args start the 0.6B reranker at 15% GPU, which a larger cap
could keep from starting. The skill's recipe still passes `"timeout_ms":30000` for a busy GPU.
