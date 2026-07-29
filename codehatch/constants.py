from __future__ import annotations

from dataclasses import dataclass
from math import inf


@dataclass(frozen=True)
class GrowthStage:
    index: int
    key: str
    name: str
    min_loc: int
    max_loc: float
    asset: str
    display_size: int


@dataclass(frozen=True)
class LanguageSpec:
    name: str
    line_comments: tuple[str, ...] = ()
    block_comments: tuple[tuple[str, str], ...] = ()
    quotes: tuple[str, ...] = ('"', "'")
    parser: str = "generic"


STAGES: tuple[GrowthStage, ...] = (
    GrowthStage(0, "egg", "蛋", 0, 499, "animations/egg/idle/idle_01.png", 116),
    GrowthStage(1, "cracked_egg", "裂纹蛋", 500, 1_999, "animations/cracked_egg/idle/idle_01.png", 130),
    GrowthStage(2, "hatchling", "幼崽", 2_000, 4_999, "animations/hatchling/idle/idle_01.png", 148),
    GrowthStage(3, "young", "小宠物", 5_000, 14_999, "animations/young/idle/idle_01.png", 170),
    GrowthStage(4, "adult", "成年宠物", 15_000, 39_999, "animations/adult/idle/idle_01.png", 198),
    GrowthStage(5, "giant", "巨型宠物", 40_000, inf, "animations/giant/idle/idle_01.png", 232),
)

AUTO_SCAN_MINUTES = 30
AUTO_SCAN_CHOICES = (0, 15, 30, 60)
APP_NAME = "码龙 CodeDrake"
APP_DIR_NAME = "CodeDrake"
STATE_SCHEMA_VERSION = 3
MAX_SCAN_ERRORS = 50
MAX_SOURCE_FILE_BYTES = 5 * 1024 * 1024

EXCLUDED_DIRECTORIES = {
    ".git", ".hg", ".svn", ".idea", ".vscode",
    "node_modules", "bower_components", "vendor",
    ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    "dist", "build", "out", "target", "coverage", ".coverage",
    ".next", ".nuxt", ".svelte-kit", ".cache", ".parcel-cache",
    "bin", "obj", "packages", "Pods", "DerivedData",
    ".gradle", ".m2", ".dart_tool", ".terraform", ".tox",
}
EXCLUDED_DIRECTORIES_CASEFOLD = frozenset(value.casefold() for value in EXCLUDED_DIRECTORIES)

SKIPPED_FILENAMES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock",
    "Cargo.lock", "composer.lock", "Pipfile.lock", "bun.lockb",
    "Gemfile.lock", "go.sum", "uv.lock",
}
SKIPPED_FILENAMES_CASEFOLD = frozenset(value.casefold() for value in SKIPPED_FILENAMES)

C_STYLE = (("/*", "*/"),)
HTML_STYLE = (("<!--", "-->"),)

LANGUAGES: dict[str, LanguageSpec] = {
    ".py": LanguageSpec("Python", ("#",), parser="python"),
    ".pyw": LanguageSpec("Python", ("#",), parser="python"),
    ".js": LanguageSpec("JavaScript", ("//",), C_STYLE, ('"', "'", "`")),
    ".jsx": LanguageSpec("JavaScript JSX", ("//",), C_STYLE, ('"', "'", "`")),
    ".mjs": LanguageSpec("JavaScript", ("//",), C_STYLE, ('"', "'", "`")),
    ".cjs": LanguageSpec("JavaScript", ("//",), C_STYLE, ('"', "'", "`")),
    ".ts": LanguageSpec("TypeScript", ("//",), C_STYLE, ('"', "'", "`")),
    ".tsx": LanguageSpec("TypeScript TSX", ("//",), C_STYLE, ('"', "'", "`")),
    ".vue": LanguageSpec("Vue", ("//",), C_STYLE + HTML_STYLE, ('"', "'", "`")),
    ".svelte": LanguageSpec("Svelte", ("//",), C_STYLE + HTML_STYLE, ('"', "'", "`")),
    ".java": LanguageSpec("Java", ("//",), C_STYLE),
    ".kt": LanguageSpec("Kotlin", ("//",), C_STYLE, ('"', "'", "`")),
    ".kts": LanguageSpec("Kotlin", ("//",), C_STYLE, ('"', "'", "`")),
    ".go": LanguageSpec("Go", ("//",), C_STYLE, ('"', "'", "`")),
    ".rs": LanguageSpec("Rust", ("//",), C_STYLE),
    ".c": LanguageSpec("C", ("//",), C_STYLE),
    ".h": LanguageSpec("C/C++ Header", ("//",), C_STYLE),
    ".cc": LanguageSpec("C++", ("//",), C_STYLE),
    ".cpp": LanguageSpec("C++", ("//",), C_STYLE),
    ".cxx": LanguageSpec("C++", ("//",), C_STYLE),
    ".hpp": LanguageSpec("C++ Header", ("//",), C_STYLE),
    ".cs": LanguageSpec("C#", ("//",), C_STYLE),
    ".fs": LanguageSpec("F#", ("//",), (("(*", "*)"),)),
    ".fsx": LanguageSpec("F#", ("//",), (("(*", "*)"),)),
    ".rb": LanguageSpec("Ruby", ("#",)),
    ".php": LanguageSpec("PHP", ("//", "#"), C_STYLE),
    ".swift": LanguageSpec("Swift", ("//",), C_STYLE),
    ".scala": LanguageSpec("Scala", ("//",), C_STYLE),
    ".dart": LanguageSpec("Dart", ("//",), C_STYLE),
    ".lua": LanguageSpec("Lua", ("--",), (("--[[", "]]"),)),
    ".r": LanguageSpec("R", ("#",)),
    ".sh": LanguageSpec("Shell", ("#",)),
    ".bash": LanguageSpec("Shell", ("#",)),
    ".zsh": LanguageSpec("Shell", ("#",)),
    ".ps1": LanguageSpec("PowerShell", ("#",), (("<#", "#>"),)),
    ".html": LanguageSpec("HTML", (), HTML_STYLE),
    ".htm": LanguageSpec("HTML", (), HTML_STYLE),
    ".css": LanguageSpec("CSS", (), C_STYLE),
    ".scss": LanguageSpec("SCSS", ("//",), C_STYLE),
    ".sass": LanguageSpec("Sass", ("//",), C_STYLE),
    ".less": LanguageSpec("Less", ("//",), C_STYLE),
    ".sql": LanguageSpec("SQL", ("--",), C_STYLE),
    ".ex": LanguageSpec("Elixir", ("#",)),
    ".exs": LanguageSpec("Elixir", ("#",)),
    ".erl": LanguageSpec("Erlang", ("%",)),
    ".hrl": LanguageSpec("Erlang", ("%",)),
    ".clj": LanguageSpec("Clojure", (";",)),
    ".cljs": LanguageSpec("ClojureScript", (";",)),
    ".groovy": LanguageSpec("Groovy", ("//",), C_STYLE),
    ".sol": LanguageSpec("Solidity", ("//",), C_STYLE),
    ".zig": LanguageSpec("Zig", ("//",), C_STYLE),
}

SCAN_RULES_TEXT = """码龙显示的是估算有效代码行数：

• 统计常见源码扩展名中的非空代码行。
• Python 使用语法标记，并排除注释和独立文档字符串。
• 其他语言会排除常见单行和块注释。
• 不统计依赖、虚拟环境、构建产物、缓存、锁文件、source map、压缩和常见生成文件。
• 不读取或上传代码内容；扫描后只保存数字和语言汇总。
• 如果项目有特殊生成目录，可在项目根目录创建 .codehatchignore，每行填写一个 glob 规则。

该数字用于直观提醒项目规模，不等同于复杂度、质量或工作量。"""
