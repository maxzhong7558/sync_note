import os
import json
import sys
import tempfile
import time
import frontmatter
from openai import OpenAI

# ================= 配置区域 =================
OBSIDIAN_VAULT_PATH = r"/Users/max/Downloads/Sample"
API_BASE_URL = "http://192.168.1.10:8000/v1"
API_KEY      = "api_key"
MODEL_NAME   = "gemma-4-12B"
RUN_MODE     = "dry"                 # live | dry
MAX_WIDTH    = 100                    # 单行最长字符数，超出折行
RETRY_TIMES  = 2                      # AI 返回空时的总尝试次数
USE_COLOR    = sys.stdout.isatty()    # 重定向到文件时自动关闭颜色
# ===========================================

client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY, timeout=60.0)

# ---------- 颜色 ----------
C_RESET  = "\033[0m"
C_CYAN   = "\033[36m"   # ai.aliases
C_YELLOW = "\033[33m"   # ai.tags
C_GREEN  = "\033[32m"   # [SUCCESS] Written
C_RED    = "\033[31m"   # 错误
C_GRAY   = "\033[90m"   # 提示/重试/兜底

def color(text, code):
    return f"{code}{text}{C_RESET}" if USE_COLOR else text

# ---------- 显示 ----------
def fmt_list(items, style):
    """列表 → 可读字符串，超长自动折行。style='tag' 时加 # 前缀。"""
    if not items:
        return "(空)"
    if style == "tag":
        items = [f"#{t}" for t in items]
    line = ", ".join(items)
    if len(line) <= MAX_WIDTH:
        return line
    indent = " " * len("    ai.aliases : ")
    out, cur = [], ""
    for it in items:
        piece = (", " if cur else "") + it
        if len(cur) + len(piece) > MAX_WIDTH:
            out.append(cur)
            cur = it
        else:
            cur += piece
    if cur:
        out.append(cur)
    return ("\n" + indent).join(out)

def log_ai_result(sug):
    print(color(f"    ai.aliases : {fmt_list(sug.get('aliases'), 'alias')}", C_CYAN))
    print(color(f"    ai.tags    : {fmt_list(sug.get('tags'), 'tag')}", C_YELLOW))

# ---------- AI 调用 ----------
def get_ai_suggestions(title, content):
    prompt = f"""Extract Obsidian metadata from this note.

Title: {title}
Content (first 1500 chars):
{content[:1500]}

Rules:
- aliases: 1-5 alternative names people might search for. If the title is already clear, include the title itself as an alias. Never empty.
- tags: 2-6 lowercase kebab-case topic tags (e.g. "macos", "shell", "deployment"). Even for short or code-only notes, infer tags from the title. Never empty.
- If content is mostly code/commands, base tags on the title.
- Output ONLY valid JSON, no markdown fences.

{{"aliases": ["..."], "tags": ["..."]}}"""
    try:
        r = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        txt = r.choices[0].message.content.replace("```json", "").replace("```", "").strip()
        data = json.loads(txt)
        return {
            "aliases": [str(x).strip() for x in (data.get("aliases") or []) if str(x).strip()],
            "tags":    [str(x).strip().lower().replace(" ", "-")
                        for x in (data.get("tags") or []) if str(x).strip()],
        }
    except Exception as e:
        print(color(f"    [!] AI Error: {e}", C_RED))
        return None

def get_ai_suggestions_with_retry(title, content):
    last = None
    for attempt in range(1, RETRY_TIMES + 1):
        sug = get_ai_suggestions(title, content)
        last = sug
        if sug and (sug["aliases"] or sug["tags"]):
            return sug
        if attempt < RETRY_TIMES:
            print(color(f"    [retry {attempt}/{RETRY_TIMES - 1}] AI 返回空，重试...", C_GRAY))
            time.sleep(1)
    return last

def fallback_meta(title, file_path):
    """AI 完全给不出时的兜底：标题当 alias，父目录名当 tag。"""
    alias = (title or "").strip()
    parent = os.path.basename(os.path.dirname(file_path)) or "inbox"
    tag = parent.strip().lower().replace(" ", "-")
    return {
        "aliases": [alias] if alias else [],
        "tags":    [tag] if tag else [],
    }

# ---------- 写入 ----------
def safe_write(file_path, post):
    tmp_fd, tmp_path = tempfile.mkstemp(
        prefix=".fm_", suffix=".md.tmp", dir=os.path.dirname(file_path)
    )
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            f.write(frontmatter.dumps(post, handler=post.handler))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, file_path)
        return True
    except Exception as e:
        print(color(f"    [!] Write Error: {e}", C_RED))
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        return False

# ---------- 主流程 ----------
def process_vault():
    if not os.path.exists(OBSIDIAN_VAULT_PATH):
        print(f"Error: Path not found: {OBSIDIAN_VAULT_PATH}")
        return

    print(f"[*] Mode: {RUN_MODE} | Model: {MODEL_NAME}")
    print(f"[*] Scanning: {OBSIDIAN_VAULT_PATH}\n")

    ok = skip = fail = fb_used = 0

    for root, _dirs, files in os.walk(OBSIDIAN_VAULT_PATH):
        for file in files:
            if not file.endswith(".md"):
                continue

            file_path = os.path.join(root, file)
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    post = frontmatter.load(f)

                print(f"[*] Processing: {file}")

                title = post.get("title", file)
                sug = get_ai_suggestions_with_retry(title, post.content)

                # AI 两次都空 → 兜底
                if not sug or (not sug["aliases"] and not sug["tags"]):
                    print(color("    [FALLBACK] AI 空结果，使用兜底规则", C_GRAY))
                    sug = fallback_meta(title, file_path)
                    fb_used += 1

                # 显示 AI 结果（带颜色）
                log_ai_result(sug)

                if not sug["aliases"] and not sug["tags"]:
                    print(color("    [SKIP] 兜底后仍为空。\n", C_GRAY))
                    skip += 1
                    time.sleep(1)
                    continue

                # 与已有值合并，保留人工/历史标签
                old_a = [str(x) for x in (post.get("aliases") or [])]
                old_t = [str(x) for x in (post.get("tags") or [])]
                post["aliases"] = sorted(set(old_a) | set(sug["aliases"]))
                post["tags"]    = sorted(set(old_t) | set(sug["tags"]))

                if RUN_MODE == "live":
                    if safe_write(file_path, post):
                        print(color(f"    [SUCCESS] Written: {file}\n", C_GREEN))
                        ok += 1
                    else:
                        print(color(f"    [FAILED] Write failed: {file}\n", C_RED))
                        fail += 1
                else:
                    print(color(f"    [DRY] would write: {file}\n", C_GRAY))
                    skip += 1

                time.sleep(1)

            except Exception as e:
                print(color(f"    [!] Error on {file}: {e}\n", C_RED))
                fail += 1

    print(f"[*] Done. ok={ok} skip={skip} fail={fail} fallback={fb_used}")


if __name__ == "__main__":
    process_vault()
