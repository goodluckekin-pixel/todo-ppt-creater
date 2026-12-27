import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

function probe(command, args = []) {
  const code = "import sys; assert sys.version_info >= (3, 10); print(sys.executable)";
  const result = spawnSync(command, [...args, "-I", "-X", "utf8", "-c", code],
    { encoding: "utf8", timeout: 5000, windowsHide: true });
  return result.status === 0 ? result.stdout.trim() : null;
}

function findPython() {
  if (process.env.TODO_PPT_PYTHON) {
    const executable = probe(process.env.TODO_PPT_PYTHON);
    if (executable) return executable;
    throw new Error("TODO_PPT_PYTHON must point to a Python 3.10+ interpreter.");
  }
  const windows = process.platform === "win32";
  const local = fileURLToPath(new URL(windows ? "../.venv/Scripts/python.exe" : "../.venv/bin/python", import.meta.url));
  const candidates = windows ? [[local], ["python"], ["py", "-3"], ["python3"]]
    : [[local], ["python3"], ["python"]];
  for (const [command, ...args] of candidates) {
    const executable = probe(command, args);
    if (executable) return executable;
  }
  const uv = spawnSync("uv", ["python", "find", "--offline", "--no-cache", "--no-python-downloads", ">=3.10"],
    { encoding: "utf8", timeout: 8000, windowsHide: true });
  if (uv.status === 0) {
    const executable = probe(uv.stdout.trim());
    if (executable) return executable;
  }
  throw new Error("Python 3.10+ unavailable. Set TODO_PPT_PYTHON to its executable.");
}

try {
  const script = fileURLToPath(new URL("./build_workbuddy.py", import.meta.url));
  const result = spawnSync(findPython(), ["-X", "utf8", "-B", script, ...process.argv.slice(2)],
    { stdio: "inherit", windowsHide: true });
  if (result.error) throw result.error;
  process.exitCode = result.status ?? 1;
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
