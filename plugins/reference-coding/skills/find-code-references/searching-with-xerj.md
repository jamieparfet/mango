# Searching with xerj

Use this when the project's References section names `xerj` index prefixes.
`<prefix>` below is one of those prefixes, and `<folder>` is the reference
folder it indexes.

## Local indexes

- **Exact symbols:** `xerj_def` and `xerj_references`, or on the command line
  `xerj def --prefix <prefix> <Symbol>`.
- **A question spanning projects:** call `xerj_search` with
  `{"prefix":"<prefix>","query":"<question>","size":8,"rerank":{"provider":"cohere","model":"rerank-v3.5","window":20}}`.
  The plain `query` string returns passages from source files and docs. Check
  `_rerank.applied` before relying on the reranked order.
- **Semantic or hybrid follow-up:** use one exact index per call. Check
  `GET /<index>/_mapping` for a field of type `semantic_text`. For example,
  call `xerj_hybrid_search` with
  `{"index":"<index>","queries":[{"query":{"match":{"body":"<question>"}}},{"query":{"semantic":{"field":"body","query":"<question>","k":8}}}],"size":8,"_source":["path"]}`.
  For semantic-only search, use `xerj_semantic_search` on that index and
  field. Never put a wildcard semantic clause across `<prefix>-*`, including
  inside a hybrid query. On a parent memory breaker response, narrow the index
  scope before retrying.
- **Command line or subagent:** `xerj def --prefix <prefix> <Symbol>` and
  `xerj search --prefix <prefix> "<keywords>"`.

Each hit's `path` is relative to `<folder>`. Use `match_line` as a starting
point when present. The hybrid example returns only paths: find the passage in
the file yourself.

After pulling new commits into `<folder>`, refresh the index with
`xerj autoindex <folder> --prefix <prefix> --workers 2`.

## Corpus Hub

When the local references have fewer than three examples, check external
repos with over 500 stars in Corpus Hub:

- **Tools:** `xerj_hub_find`, `xerj_hub_def`, `xerj_hub_ask` (these search only
  locally cached packs and never download).
- **Command line:** `xerj hub find "<topic>"`, `xerj hub pull <slug>`,
  `xerj ask --corpus <slug> "<question>"`.
