"""Static project health checks for contributors and AI agents (no network, no DB writes).

Checks: Python/spec syntax, top-level internal import cycles, JS syntax (if node exists),
I18N ru/en parity + placeholder parity + no em dash, no CDN assets, .env.example has no secrets.
"""
import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

I18N_NODE = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const m = src.match(/const I18N\s*=\s*(\{[\s\S]*?\n\});/);
if (!m) { console.error('I18N block not found'); process.exit(2); }
const I18N = vm.runInNewContext('(' + m[1] + ')');
const issues = [];
const keysR = Object.keys(I18N.ru || {}).sort();
const keysE = Object.keys(I18N.en || {}).sort();
const missE = keysR.filter(k => !(k in I18N.en));
const missR = keysE.filter(k => !(k in I18N.ru));
if (missE.length) issues.push('missing in en: ' + missE.join(', '));
if (missR.length) issues.push('missing in ru: ' + missR.join(', '));
const ph = (s) => (String(s).match(/\{\w+\}/g) || []).sort().join(',');
for (const k of keysR) {
  if (k in I18N.en && ph(I18N.ru[k]) !== ph(I18N.en[k])) issues.push('placeholder mismatch ' + k + ': ' + ph(I18N.ru[k]) + ' vs ' + ph(I18N.en[k]));
}
for (const loc of ['ru', 'en']) {
  for (const [k, v] of Object.entries(I18N[loc] || {})) {
    if (String(v).includes('\u2014')) issues.push('em dash in ' + loc + '.' + k);
  }
}
if (issues.length) { console.error(issues.join('\n')); process.exit(1); }
console.log(JSON.stringify({ keys: keysR.length }));
"""


def _top_deps(app_dir: Path, known: set) -> dict:
    graph = {}
    for p in sorted(app_dir.glob("*.py")):
        deps = set()
        tree = ast.parse(p.read_text("utf-8"), filename=str(p))
        for n in tree.body:
            found = set()
            if isinstance(n, ast.ImportFrom):
                if n.level == 1:
                    if n.module:
                        found.add(n.module.split(".")[0])
                    for a in n.names:
                        if a.name in known:
                            found.add(a.name)
                elif n.module and n.module.startswith("app."):
                    parts = n.module.split(".")
                    if len(parts) > 1:
                        found.add(parts[1])
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name.startswith("app."):
                        found.add(a.name.split(".")[1])
            deps |= {f for f in found if f in known and f != p.stem}
        graph[p.stem] = deps
    return graph


def _cycles(graph: dict) -> list:
    visited, stack, found = {}, [], []

    def dfs(u):
        visited[u] = 1
        stack.append(u)
        for v in sorted(graph.get(u, ())):
            if visited.get(v, 0) == 0:
                dfs(v)
            elif visited.get(v) == 1:
                found.append(stack[stack.index(v):] + [v])
        stack.pop()
        visited[u] = 2

    for node in sorted(graph):
        if not visited.get(node):
            dfs(node)
    return found


def main() -> int:
    checks = []

    def run_check(name, fn):
        try:
            detail = fn()
            checks.append((True, name, detail or "ok"))
        except Exception as e:
            checks.append((False, name, str(e)))

    def py_syntax():
        files = list((ROOT / "app").rglob("*.py")) + [ROOT / "run.py"] + list((ROOT / "scripts").glob("*.py"))
        for p in files:
            ast.parse(p.read_text("utf-8"), filename=str(p))
        compile((ROOT / "app.spec").read_text("utf-8"), "app.spec", "exec")
        return f"{len(files)} files + app.spec parsed"

    def import_dag():
        app_dir = ROOT / "app"
        known = {p.stem for p in app_dir.glob("*.py")}
        graph = _top_deps(app_dir, known)
        cyc = _cycles(graph)
        if cyc:
            raise RuntimeError("Top-level import cycles: " + repr(cyc[:3]))
        return f"{len(graph)} modules, 0 top-level cycles"

    node = shutil.which("node")

    def js_syntax():
        if not node:
            return "skipped (node not on PATH)"
        subprocess.run([node, "--check", str(ROOT / "app" / "static" / "app.js")], check=True, capture_output=True)
        return "node --check passed"

    def i18n():
        if not node:
            return "skipped (node not on PATH)"
        r = subprocess.run([node, "-e", I18N_NODE, str(ROOT / "app" / "static" / "app.js")], capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        data = json.loads(r.stdout)
        return f"ru/en parity + placeholders + no em dash ({data['keys']} keys)"

    def cdn_check():
        html = (ROOT / "app" / "static" / "index.html").read_text("utf-8")
        css = (ROOT / "app" / "static" / "style.css").read_text("utf-8")
        if re.search(r"<script[^>]+src=[\"']https?:", html) or re.search(r"<link[^>]+href=[\"']https?:", html):
            raise RuntimeError("External script/link tag in index.html")
        if re.search(r"url\(\s*['\"]?https?:", css):
            raise RuntimeError("External url() in style.css")
        return "no external CDN scripts/styles/fonts"

    def env_example():
        env_f = ROOT / ".env.example"
        for line in env_f.read_text("utf-8").splitlines():
            if "API_KEY=" in line:
                key, val = line.split("=", 1)
                if val.strip():
                    raise RuntimeError(f"{env_f.name} has non-empty value for {key.strip()}")
        return "API key values empty"

    run_check("Python & PyInstaller spec syntax", py_syntax)
    run_check("Internal top-level import DAG (no cycles)", import_dag)
    run_check("Frontend JS syntax", js_syntax)
    run_check("I18N consistency & UI typography rules", i18n)
    run_check("Offline frontend (no CDN)", cdn_check)
    run_check("No secrets in .env.example", env_example)

    ok_all = True
    for ok, name, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
        ok_all = ok_all and ok
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
