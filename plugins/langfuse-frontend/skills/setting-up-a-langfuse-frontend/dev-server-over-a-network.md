# A dev server reached over a network

For an app on Vite and TanStack Router's file routes, built from Langfuse's UI,
whose browser reaches the Vite dev server over a network (a VPN, a LAN, a
remote machine) rather than on the same machine. Vite's dev server is built for
localhost: it sends every module as its own request, unminified, uncompressed,
with its source map inlined. An app on Langfuse's UI is heavy in dev: every
page loads every Lucide icon through `@langfuse/icons`, and without route
splitting every page loads every route's libraries (charts, editors, the agent
SDK). One app measured 775 requests and 61 MB for a single cold page load.

Three settings in `<app>/vite.config.ts` bring that to 334 requests and 3.6 MB.
A production build is not affected by any of them.

| Setting | What it does | Cold load after it (measured) |
|---|---|---|
| None | | 775 requests, 61 MB |
| 1. Route code-splitting | A page loads only its own route's code and libraries | 334 requests, 33.4 MB |
| 2. Gzip on the dev server | Compresses every JavaScript, CSS, HTML and JSON response | 334 requests, 7.7 MB |
| 3. No source maps on pre-bundled libraries | Drops the inlined maps of `node_modules/.vite/deps/` files | 334 requests, 3.6 MB |

Vite 8.3.8, `@tanstack/router-plugin` 1.169, `@polka/compression`
1.0.0-next.28. A warm reload was about 0.1 MB before and after: the
pre-bundled libraries are served `Cache-Control: immutable` and the app's own
modules answer 304. The cold load is what hurts, and it comes back whenever
Vite re-optimizes its dependencies: the `?v=` hash on every library changes
after a lockfile or `vite.config.ts` change, so after most merges.

## 1. Route code-splitting

```ts
tanstackRouter({
  target: "react",
  autoCodeSplitting: true,
}),
```

Three mature projects do this: full-stack-fastapi-template
(`frontend/vite.config.ts`), Prefect (`ui-v2/vite.config.ts`, where it is
`!process.env.VITEST`) and open-swe (TanStack Start splits by default).

- Leave it on in Vitest too, unless the route tests cannot wait. A route test
  that renders the router waits for the split route to load. Under a loaded
  machine Testing Library's default 1 s `findBy*` timeout was too short; with
  `configure({ asyncUtilTimeout: 3000 })` in the Vitest setup file every route
  test passed with splitting on. Prefect instead turns splitting off under
  Vitest.
- Late dependency discovery: if a library is imported only inside a split
  route and Vite's startup scan misses it, Vite re-optimizes and force-reloads
  the page on first navigation (open-swe's `ui/vite.config.ts` comment above
  `SHIKI_LANGS`). Check it: visit every page in one session and look for
  `new dependencies optimized` or `reload` in Vite's log; list a missed library
  in `optimizeDeps.include`.

## 2. Gzip on the dev server

Vite compresses responses only in `vite preview` (it bundles
`@polka/compression` and mounts it in `preview()`), never in the dev server.
Add the same middleware to the dev server:

```ts
import compression from "@polka/compression";

const devCompression: Plugin = {
  name: "dev-compression",
  apply: "serve",
  configureServer(server) {
    server.middlewares.use(
      compression({ mimes: /javascript|css|html|json|svg/i }),
    );
  },
};
```

and put it in the dev server's plugins (`plugins: [...(isBuild ? [] :
[devCompression]), …]`). `pnpm add -D @polka/compression` (with `-w` when
`<app>` is a pnpm workspace root).

- `configureServer` without a returned function mounts the middleware before
  Vite's own, so it wraps Vite's responses and the `server.proxy` ones.
- The `mimes` option leaves out `text/event-stream`, which the default
  (`/text|javascript|\/json|xml/i`) matches. The middleware does not flush, so
  it would hold back the events of a streamed response (an agent's stream, an
  MCP stream) through the proxy. Check it with a stream: no
  `Content-Encoding`, and the first event arrives before the stream ends.
- It skips `HEAD` requests, so check it with a `GET`:
  `curl -s -o /dev/null -D - -H 'Accept-Encoding: gzip' <url>`.
- No reference project compresses its dev server: this plugin is invented.

## 3. No source maps on pre-bundled libraries

The libraries Vite pre-bundles are served with their source maps inlined as
base64: 4.0 MB of a 7.7 MB gzipped page load, measured. Vite 8 has no option to turn
them off: `optimizeDeps.rolldownOptions.output` omits `sourcemap`. A transform
that returns an empty map does it: Vite's `send` injects no map when a
module's map has empty `mappings`, and Vite's types use `{ mappings: "" }` for
"no source map". The returned code must differ from the code passed in: when a
transform returns it unchanged (a library with no imports to rewrite, such as
`tailwind-merge`), Vite keeps the map it loaded and ignores the returned one.
A newline does it.

```ts
const noDepSourcemaps: Plugin = {
  name: "no-dep-sourcemaps",
  apply: "serve",
  transform(code, id) {
    if (id.includes("/node_modules/.vite/deps/"))
      return { code: `${code}\n`, map: { mappings: "" } };
  },
};
```

- What it costs: an error or breakpoint inside a library shows a line of
  Vite's pre-bundled file (readable, unminified) instead of the library's own
  source. The app's own modules keep their maps. Ask the operator before
  adding it if they debug inside libraries in the browser.
- Check it: every library file the page loads ends without `sourceMappingURL`, the app's own
  modules still end with `//# sourceMappingURL=data:`, and the page renders
  with no console errors.
- No reference project does this: this plugin is invented.

## Measured and left out

- `experimental.bundledDev: true` (Vite 8): 11 requests and 15.4 MB (with
  splitting, before gzip). Vite marks it highly experimental, its hot update
  rules differ, an edit rebuilds and resends the ~10 MB main bundle, and it
  still bundles every Lucide icon.
- Icons: `@langfuse/icons`'s generated index wraps every Lucide icon, so dev
  loads all of them (about 0.42 MB gzipped, after the three settings) and
  evaluates ~2,000 icon modules. The build tree-shakes them. Splitting the
  index into one file per icon and rewriting the imports in dev (the idea
  behind Next.js's `optimizePackageImports`) would need an invented plugin.

## Measuring

Measure a change to the dev server before and after it, by requests and bytes
on the wire of one cold load of a page, never by time on a machine that is
doing other work. A headless Chromium with the cache off, counting
`Network.loadingFinished`'s `encodedDataLength` (the bytes sent, compressed
when compressed):

```js
import { chromium } from "playwright";

const browser = await chromium.launch();
const context = await browser.newContext();
const page = await context.newPage();
const cdp = await context.newCDPSession(page);
await cdp.send("Network.enable");
await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
let requests = 0;
let bytes = 0;
cdp.on("Network.loadingFinished", (e) => {
  requests++;
  bytes += e.encodedDataLength;
});
await page.goto(process.argv[2], { waitUntil: "networkidle" });
console.log({ requests, MB: +(bytes / 1e6).toFixed(1) });
await browser.close();
```

- Wait for Vite's dependency optimization to finish before measuring: the first
  load after a config change re-optimizes and is slower, not heavier.
- A warm reload needs a persistent profile
  (`chromium.launchPersistentContext(<dir>)`): a `newContext()` is incognito,
  its in-memory cache drops large files, and a reload re-downloads them.
- Check what is in a large pre-bundled chunk by counting the package paths in
  it: `grep -oE 'node_modules/(\.pnpm/[^/]+/node_modules/)?(@[^/"]+/)?[^/"]+/' <file> | sort | uniq -c | sort -rn`.
