#!/usr/bin/env node
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { spawn } from "node:child_process";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const pythonWrapper = resolve(repoRoot, "scripts", "release", "publish_release.py");
const args = process.argv.slice(2);

const child = spawn("python", [pythonWrapper, ...args], { stdio: "inherit" });

child.on("error", (error) => {
  console.error(error);
  process.exitCode = 1;
});

child.on("close", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
    return;
  }

  process.exit(code ?? 1);
});
