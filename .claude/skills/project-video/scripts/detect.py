"""What kind of project is this, how can it be filmed, and which tools are here?   python3 detect.py [PROJECT]

A first guess from file names and dependencies, with the reason. Read the docs and the code before you trust it.
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

SKIP = {"node_modules", ".git", "dist", "build", "out", "target", "vendor", "venv", ".venv", "__pycache__", ".next", "archive", "coverage", ".claude", ".pytest_cache"}
# type: (how to film it, words in dependency files, file names)
KINDS = {
    "web": ("web scenes (record_web.mjs)", r"next|react-dom|vue|nuxt|svelte|@angular/core|astro|solid-js|django|flask|laravel/framework|rails|streamlit|gradio|dash", ["index.html", "next.config.*", "vite.config.*"]),
    "mobile": ("clip scenes from an emulator or device (references/recording.md)", r"react-native|expo|@capacitor/core|@ionic/\w+|kivy", ["pubspec.yaml", "AndroidManifest.xml", "Podfile", "*.xcodeproj"]),
    "desktop": ("clip scenes with screen.py", r"electron|@tauri-apps/api|tauri|pyqt[56]|pyside[26]|wxpython|egui|gtk4?|javafx\S*", ["tauri.conf.json", "*.xaml"]),
    "api": ("terminal scenes with curl, or web scenes on the API docs page", r"fastapi|express|koa|@nestjs/core|hono|gin-gonic/gin|djangorestframework|actix-web|axum|spring-boot\S*|fastify|flask-restful", ["openapi.*", "swagger.*", "*.postman_collection.json", "*.proto"]),
    "ai": ("terminal or web scenes with real input and real output", r"torch|tensorflow|transformers|scikit-learn|langchain\S*|langgraph|openai|anthropic|@anthropic-ai/sdk|llama-index\S*|crewai|onnxruntime|@ai-sdk/\w+", ["*.ipynb", "Modelfile"]),
    "cli": ("terminal scenes", r"click|typer|commander|yargs|clap|cobra|oclif|@oclif/core|rich", []),
    "automation": ("terminal scenes, or web scenes on the workflow screen", r"apache-airflow|prefect|dagster|n8n\S*|celery|scrapy|temporalio", []),
}
DEPS = ["package.json", "pyproject.toml", "requirements*.txt", "Cargo.toml", "go.mod", "composer.json", "Gemfile", "pom.xml", "build.gradle*"]
TOOLS = {"ffmpeg": "all videos", "ffprobe": "all videos", "uv": "runs the scripts with their libraries", "node": "web scenes", "docker": "test systems of many projects",
         "Xvfb": "desktop programs, hidden screen", "xdotool": "clicks in desktop programs", "adb": "Android", "emulator": "Android", "xcrun": "iPhone (Mac only)", "tesseract": "optional: read text in pictures"}


def files(root, depth=4):
    for d, subs, names in os.walk(root):
        subs[:] = [s for s in subs if s not in SKIP and len(Path(d, s).relative_to(root).parts) <= depth]
        yield from (Path(d, n) for n in names)


def detect(root):
    all_files, found = list(files(root)), {}
    deps = {}
    for f in all_files:
        if any(f.match(p) for p in DEPS):
            text = f.read_text("utf8", "ignore")
            if f.name == "package.json":
                try:
                    j = json.loads(text)
                    if j.get("bin"):
                        found.setdefault("cli", []).append(f"{f.relative_to(root)} has a command")
                    text = "\n".join([*j.get("dependencies", {}), *j.get("devDependencies", {})])
                except ValueError:
                    pass
            if re.search(r"^\[(project\.scripts|\[bin\]\])|^\[\[bin\]\]", text, re.M):
                found.setdefault("cli", []).append(f"{f.relative_to(root)} has a command")
            deps[f] = text
    for kind, (_, words, names) in KINDS.items():
        for f, text in deps.items():
            hits = sorted(set(re.findall(rf"(?<![\w@/.-])(?:{words})(?![\w-])", text, re.I)))
            if hits:
                found.setdefault(kind, []).append(f"{f.relative_to(root)}: {', '.join(hits[:4])}")
        for f in all_files:
            if any(f.match(n) for n in names):
                found.setdefault(kind, []).append(str(f.relative_to(root)))
    pick = lambda *pats: sorted({str(f.relative_to(root)) for f in all_files if any(f.match(p) for p in pats)})[:12]
    return {
        "types": {k: {"why": v[:4], "film_with": KINDS[k][0]} for k, v in sorted(found.items(), key=lambda x: -len(x[1]))} or {"unknown": {"film_with": "read the README; if it has no screen, use terminal scenes"}},
        "read_first": pick("README*", "DEMO*", "FEATURES*", "CHANGELOG*", "docs/*.md"),
        "how_to_start": pick("Makefile", "docker-compose*.y*ml", "compose*.y*ml", "Procfile", "justfile"),
        "safe_test_system": pick("playwright.config.*", "cypress.config.*", "*seed*", "*fixture*", "stack.ts"),
        "videos_already_here": [str(p.relative_to(root)) for p in sorted((root / "presentation").rglob("*.mp4")) if "project-video" not in p.parts],
    }


def tools():
    sys.path.insert(0, str(Path(__file__).parent))
    from voice import kokoro_dir
    out = {t: ("yes" if shutil.which(t) else "no") + f" ({why})" for t, why in TOOLS.items()}
    out["kokoro voice files"] = "yes" if kokoro_dir() else "no (references/dependencies.md)"
    if shutil.which("ffmpeg"):
        have = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        miss = [f for f in ("ass", "zoompan", "sidechaincompress", "loudnorm", "alimiter", "drawtext", "xstack", "freezedetect") if f" {f} " not in have]
        out["ffmpeg filters"] = "missing: " + ", ".join(miss) if miss else "yes"
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    print(json.dumps({**detect(root), "tools": tools()}, indent=1))
