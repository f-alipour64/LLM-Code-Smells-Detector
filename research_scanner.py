import warnings
warnings.filterwarnings("ignore")
import ast
import json
import argparse
from pathlib import Path

LLM_PROVIDERS = ["openai", "anthropic", "google.generativeai", "langchain", "groq", "mistralai"]
LLM_METHODS = ["create", "generate", "invoke", "chat", "complete", "generate_content"]

class LLMSmellDetector(ast.NodeVisitor):
    def __init__(self, filename):
        self.filename = filename
        self.smells = []
        self.in_try_block = False
        self.current_function = "Global"
        self.imported_modules = set() # ذخیره ایمپورت‌ها

    def add_smell(self, node, smell_type, details):
        self.smells.append({
            "file": self.filename,
            "line": getattr(node, 'lineno', None),
            "function": self.current_function,
            "smell_type": smell_type,
            "details": details
        })

    def visit_FunctionDef(self, node):
        old_function = self.current_function
        self.current_function = node.name
        self.generic_visit(node)
        self.current_function = old_function

    def visit_Try(self, node):
        self.in_try_block = True
        self.generic_visit(node)
        self.in_try_block = False

    def visit_Import(self, node):
        for alias in node.names:
            self.imported_modules.add(alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module:
            self.imported_modules.add(node.module)
        self.generic_visit(node)

    def get_full_name(self, node):
        if isinstance(node, ast.Name): return node.id
        elif isinstance(node, ast.Attribute):
            base = self.get_full_name(node.value)
            return f"{base}.{node.attr}" if base else node.attr
        elif isinstance(node, ast.Call): return self.get_full_name(node.func)
        return ""

    def visit_Call(self, node):
        full_name = self.get_full_name(node).lower()

        # ۱. فیلتر اصلی: آیا اصلاً کتابخانه LLM در این فایل ایمپورت شده است؟
        has_llm_import = any(provider in imp for imp in self.imported_modules for provider in LLM_PROVIDERS)
        
        if not has_llm_import:
            # اگر فایل اصلاً openai یا langchain را ایمپورت نکرده باشد، کلاً نادیده گرفته می‌شود
            self.generic_visit(node)
            return

        # ۲. آیا این فراخوانی مربوط به LLM است؟
        is_llm_call = any(provider in full_name for provider in LLM_PROVIDERS) or \
                      any(method in full_name for method in LLM_METHODS)

        if is_llm_call:
            # --- Smell 1: نبود مدیریت خطا ---
            if not self.in_try_block:
                self.add_smell(node, "Missing Error Handling", 
                               f"API call '{full_name}' is NOT wrapped in a try-except block.")

            has_cost_limit = False
            for kw in node.keywords:
                # --- Smell 3: نبود محدودیت هزینه ---
                if kw.arg in ["max_tokens", "max_completion_tokens", "timeout"]:
                    has_cost_limit = True

                # --- Smell 2: هاردکد کردن پرامپت ---
                if kw.arg in ["prompt", "messages", "content", "system", "input"]:
                    if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        self.add_smell(node, "Hardcoded Prompt", f"Hardcoded string found in '{kw.arg}'.")
                    elif isinstance(kw.value, (ast.List, ast.Dict)):
                        for sub_node in ast.walk(kw.value):
                            if isinstance(sub_node, ast.Constant) and isinstance(sub_node.value, str):
                                if len(sub_node.value) > 20: 
                                    self.add_smell(node, "Hardcoded Prompt", f"Hardcoded string found in '{kw.arg}': '{sub_node.value[:30]}...'")
                                    break
            
            if not has_cost_limit and any(m in full_name for m in ["create", "generate", "completion"]):
                 self.add_smell(node, "Missing Cost Limit", 
                                f"API call '{full_name}' does not specify 'max_tokens' or 'timeout'.")
                 self.generic_visit(node)

def analyze_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
        detector = LLMSmellDetector(str(file_path))
        detector.visit(tree)
        return detector.smells
    except Exception:
        return []

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_path", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results.json"))
    args = parser.parse_args()

    all_smells = []
    file_count = 0

    for py_file in args.repo_path.rglob("*.py"):
        if any(part in {".git", "venv", ".venv", "__pycache__"} for part in py_file.parts): continue
        file_count += 1
        if file_count % 50 == 0:  # هر ۵۰ فایل یکبار چاپ کن
            print(f"Analyzing {file_count} files...")
        all_smells.extend(analyze_file(py_file))

    summary = {
        "files_analyzed": file_count,
        "total_smells_found": len(all_smells),
        "frequency_by_type": {
            "Hardcoded Prompt": sum(1 for s in all_smells if s["smell_type"] == "Hardcoded Prompt"),
            "Missing Error Handling": sum(1 for s in all_smells if s["smell_type"] == "Missing Error Handling"),
            "Missing Cost Limit": sum(1 for s in all_smells if s["smell_type"] == "Missing Cost Limit")
        },
        "details": all_smells
    }

    args.out.write_text(json.dumps(summary, indent=4, ensure_ascii=False), encoding="utf-8")
    
    print("\n--- 📊 RESEARCH ANALYSIS RESULTS (V2) ---")
    print(f"Files Analyzed: {summary['files_analyzed']}")
    print(f"Total Smells Found: {summary['total_smells_found']}")
    print(f"🔴 Hardcoded Prompts: {summary['frequency_by_type']['Hardcoded Prompt']}")
    print(f"🟡 Missing Error Handling: {summary['frequency_by_type']['Missing Error Handling']}")
    print(f"🔵 Missing Cost Limit: {summary['frequency_by_type']['Missing Cost Limit']}")
    print(f"Detailed JSON saved to: {args.out}")

if __name__ == "__main__":
    main()