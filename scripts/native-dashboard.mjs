// Native dashboard launcher: runs frontend + backend without Docker.
// Uses DATABASE_URL from .env when provided, or optional Ubuntu WSL on Windows.
import { execFileSync, spawn } from "node:child_process";
import { createHmac } from "node:crypto";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { parseEnv } from "node:util";

const root = fileURLToPath(new URL("../", import.meta.url));
const frontend = path.join(root, "frontend");
const backend = path.join(root, "backend");
const envPath = path.join(root, ".env");
if (!existsSync(envPath)) {
  throw Error("Missing .env file. Copy .env.example to .env and configure your keys first.");
}
const config = parseEnv(readFileSync(envPath, "utf8"));
if (!config.APP_SETTINGS_ENCRYPTION_KEY) {
  throw Error("Configure APP_SETTINGS_ENCRYPTION_KEY in .env");
}

const origin = config.NEXT_PUBLIC_APP_URL || "http://localhost:3001";
const port = new URL(origin).port || "3001";
const next = path.join(frontend, "node_modules/next/dist/bin/next");

const baseEnv = {
  ...process.env,
  ...config,
  NEXT_PUBLIC_SELF_HOST: "true",
  BETTER_AUTH_URL: origin,
  SUPOCLIP_NATIVE_WEB: "1",
  NEXT_PUBLIC_NATIVE_WORKSPACE: "1",
  DISABLE_SIGN_UP: "true",
  NEXT_BUILD_DIR: ".next-native",
  NEXT_PUBLIC_APP_URL: origin,
  NEXT_PUBLIC_API_URL: config.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  NEXT_PUBLIC_MAX_VIDEO_UPLOAD_BYTES: config.NEXT_PUBLIC_MAX_VIDEO_UPLOAD_BYTES || "8000000000",
  BACKEND_INTERNAL_URL: config.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000",
  NEXT_TELEMETRY_DISABLED: "1",
};

if (process.argv.includes("--build")) {
  execFileSync(process.execPath, [next, "build"], { cwd: frontend, env: baseEnv, stdio: "inherit" });
  process.exit(0);
}

if (!existsSync(path.join(frontend, baseEnv.NEXT_BUILD_DIR, "BUILD_ID"))) {
  throw Error("Run Start-Dashboard.ps1 -Build (or node scripts/native-dashboard.mjs --build) first");
}

const children = [];
function launch(command, args, options) {
  const child = spawn(command, args, { stdio: "inherit", windowsHide: true, ...options });
  children.push(child);
  child.once("exit", (code) => {
    for (const other of children) if (other !== child) other.kill();
    process.exit(code ?? 1);
  });
}

function findLocalPython() {
  const candidates = [
    process.env.SUPOCLIP_BACKEND_PYTHON,
    path.join(backend, ".venv/Scripts/python.exe"),
    path.join(backend, ".venv/bin/python"),
  ].filter(Boolean);
  for (const candidate of candidates) {
    if (existsSync(candidate)) return candidate;
  }
  return process.platform === "win32" ? "python" : "python3";
}

if (config.DATABASE_URL) {
  const env = { ...baseEnv, DATABASE_URL: config.DATABASE_URL };
  const asyncDbUrl = config.DATABASE_URL.startsWith("postgresql+asyncpg:")
    ? config.DATABASE_URL
    : config.DATABASE_URL.replace(/^postgresql:/, "postgresql+asyncpg:");
  const backendEnv = {
    ...env,
    DATABASE_URL: asyncDbUrl,
    PYTHONPATH: backend,
    TEMP_DIR: config.TEMP_DIR || path.join(root, "desktop-output/uploads"),
    CORS_ORIGINS: config.CORS_ORIGINS || origin,
    REDIS_HOST: config.REDIS_HOST || "127.0.0.1",
  };
  const python = findLocalPython();
  launch(python, ["-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", "8000"], { cwd: backend, env: backendEnv });
  launch(python, ["-m", "src.workers.run_workers"], { cwd: backend, env: backendEnv });
  launch(python, ["-m", "arq", "src.workers.ai_worker.AIWorkerSettings"], { cwd: backend, env: backendEnv });
  launch(process.execPath, ["--require", "./server-request-timeout.cjs", next, "start", "-H", "127.0.0.1", "-p", port], { cwd: frontend, env });
} else if (process.platform === "win32") {
  const distro = process.env.SUPOCLIP_WSL_DISTRO || "Ubuntu";
  const wsl = ["-d", distro];
  const ubuntu = (args, input) =>
    execFileSync("wsl.exe", [...wsl, ...args], { cwd: root, input, encoding: "utf8", windowsHide: true }).trim();
  try {
    ubuntu(["-u", "root", "--", "systemctl", "start", "postgresql", "redis-server"]);
  } catch (err) {
    throw Error(
      `Could not start PostgreSQL/Redis in WSL distro '${distro}'. Either use Docker (docker compose up -d --build) or set DATABASE_URL in .env. (${err.message})`
    );
  }
  const password = createHmac("sha256", config.APP_SETTINGS_ENCRYPTION_KEY).update("native-dashboard-db-v1").digest("hex");
  const db = "supoclip_native";
  const env = { ...baseEnv, DATABASE_URL: `postgresql://${db}:${password}@127.0.0.1:5432/${db}` };
  const sql = (query, database = "postgres") =>
    ubuntu(["-u", "postgres", "--", "psql", "-XqtA", "-v", "ON_ERROR_STOP=1", "-d", database], query);
  if (!sql("SELECT 1 FROM pg_roles WHERE rolname='supoclip_native'")) {
    sql(`CREATE ROLE supoclip_native LOGIN PASSWORD '${password}'`);
  }
  if (!sql("SELECT 1 FROM pg_database WHERE datname='supoclip_native'")) {
    sql("CREATE DATABASE supoclip_native OWNER supoclip_native");
  }
  if (!sql("SELECT to_regclass('public.users')", db)) {
    sql("BEGIN; SET ROLE supoclip_native;\n" + readFileSync(path.join(root, "init.sql"), "utf8") + "\nCOMMIT;", db);
  }
  const linuxRoot = ubuntu(["--", "pwd"]);
  const backendEnv = {
    ...env,
    DATABASE_URL: env.DATABASE_URL.replace("postgresql:", "postgresql+asyncpg:"),
    WSLENV: [process.env.WSLENV, "DATABASE_URL"].filter(Boolean).join(":"),
  };
  launch("wsl.exe", [...wsl, "--", "bash", linuxRoot + "/scripts/native-workers.sh"], { cwd: root, env: backendEnv });
  launch(process.execPath, ["--require", "./server-request-timeout.cjs", next, "start", "-H", "127.0.0.1", "-p", port], { cwd: frontend, env });
} else {
  throw Error("Set DATABASE_URL and REDIS_HOST in .env to run natively, or use ./start.sh (Docker Compose).");
}
