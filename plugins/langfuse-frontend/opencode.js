// OpenCode (V2) entry point of a mango plugin. Every plugin folder carries an identical copy:
// OpenCode installs one plugin folder at a time, so the copies cannot share a file.
//
// It registers each skills/<id>/SKILL.md as an OpenCode skill with the id <id>, and each server
// in the folder's .mcp.json (if any) as an OpenCode MCP server. A server's headersHelper is
// run once, when the plugin loads, and its JSON output is merged into the request headers.
// Plain JavaScript with no dependencies, as obra/superpowers' .opencode/plugins/superpowers.js.

import { execFile } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const root = path.dirname(fileURLToPath(import.meta.url));
const manifest = JSON.parse(fs.readFileSync(path.join(root, ".claude-plugin", "plugin.json"), "utf8"));
const log = (...args) => console.error(`[mango ${manifest.name}]`, ...args);

// Reads the top-level `key: value` lines of a SKILL.md's frontmatter, with `>` and `|` block
// scalars and one pair of surrounding quotes. Continuation lines are joined with spaces.
export function parseSkill(text) {
  const match = text.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);
  if (!match) return { frontmatter: {}, body: text };
  const frontmatter = {};
  let key = null;
  for (const line of match[1].split(/\r?\n/)) {
    const field = line.match(/^([A-Za-z0-9_-]+):\s*(.*)$/);
    if (field) {
      key = field[1];
      frontmatter[key] = /^[>|][+-]?$/.test(field[2]) ? "" : field[2];
    } else if (key && line.trim()) {
      frontmatter[key] = `${frontmatter[key]} ${line.trim()}`.trim();
    }
  }
  for (const name of Object.keys(frontmatter)) {
    frontmatter[name] = frontmatter[name].replace(/^(["'])([\s\S]*)\1$/, "$2");
  }
  return { frontmatter, body: match[2] };
}

function readSkills() {
  const dir = path.join(root, "skills");
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith("."))
    .map((entry) => path.join(dir, entry.name, "SKILL.md"))
    .filter((file) => fs.existsSync(file))
    .map((file) => {
      const id = path.basename(path.dirname(file));
      const { frontmatter, body } = parseSkill(fs.readFileSync(file, "utf8"));
      return {
        id,
        name: frontmatter.name || id,
        ...(frontmatter.description ? { description: frontmatter.description } : {}),
        path: file,
        content: body,
      };
    });
}

async function helperHeaders(command) {
  const { stdout } = await promisify(execFile)("/bin/sh", ["-c", command], { timeout: 30_000 });
  return JSON.parse(stdout);
}

// Claude Code's .mcp.json shapes ("http" with headers and headersHelper; "stdio" with command,
// args and env) as OpenCode's Mcp.RemoteConfig and Mcp.LocalConfig.
async function readMcpServers() {
  const file = path.join(root, ".mcp.json");
  if (!fs.existsSync(file)) return [];
  const servers = [];
  for (const [name, server] of Object.entries(JSON.parse(fs.readFileSync(file, "utf8")).mcpServers ?? {})) {
    try {
      if (server.url) {
        const headers = { ...server.headers };
        if (server.headersHelper) Object.assign(headers, await helperHeaders(server.headersHelper));
        servers.push([name, { type: "remote", url: server.url, headers, oauth: false }]);
      } else if (server.command) {
        servers.push([
          name,
          {
            type: "local",
            command: [server.command, ...(server.args ?? [])],
            ...(server.env ? { environment: server.env } : {}),
          },
        ]);
      }
    } catch (error) {
      log(`MCP server "${name}" not registered:`, error);
    }
  }
  return servers;
}

async function setup(ctx) {
  const skills = readSkills();
  await ctx.skill.transform((editor) => {
    for (const skill of skills) {
      try {
        editor.add(skill);
      } catch (error) {
        log(`skill "${skill.id}" rejected:`, error);
      }
    }
  });

  const servers = await readMcpServers();
  if (servers.length) {
    await ctx.mcp.transform((editor) => {
      for (const [name, config] of servers) editor.set(name, config);
    });
  }
}

export default { id: `mango.${manifest.name}`, setup };
