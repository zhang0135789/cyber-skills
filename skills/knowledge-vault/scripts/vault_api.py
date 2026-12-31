#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""vault_api.py — 赛博大脑 vault 远程写入 API（纯标准库 http.server）。

跑在能访问 vault 文件系统的服务器上（推荐 Docker：deploy/vault-api.compose.yaml），
供远程 skill 经 HTTP 写入 vault。保留赛博大脑 frontmatter/署名/双链规范。
kb_ops.py 设 KB_REMOTE_URL 即走本 API。

环境变量：
  KB_VAULT       vault 路径（容器内默认 /vault）
  KB_HOST_VAULT  vault 宿主路径（仅用于 /health 展示，便于排查）
  KB_API_PORT    监听端口（默认 3783）
  KB_API_TOKEN   鉴权 token（强烈建议设置，否则裸奔）

安全与健壮性：
  - /add 的 dir 做路径穿越校验，禁止写出 vault
  - 笔记名子串匹配多命中时返回 candidates，由调用方确认，避免改错文件
  - 覆盖写之前自动快照到 <vault>/.kb_versions/<笔记名>/，每条保留最近 10 份
  - PermissionError 返回修复指引（容器 uid 与文件属主不一致场景）

v0.3.1 统一入口：无 token / WebSocket 请求透传给 KB_PROXY_URL（内网 DeepTutor）。
v0.3.2 统一鉴权：全入口一把 token。X-API-Token 头 → vault 本体；?token= 首访
（种 Cookie kb_token）或带该 Cookie → 透传 DeepTutor；无凭证 → 401。
"""
import os
import re
import json
import shutil
import socket
import datetime
import urllib.request
import urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote as urlquote

VAULT = Path(os.environ.get("KB_VAULT", r"D:\work\obsidian\贾维斯"))
PORT = int(os.environ.get("KB_API_PORT", "3783"))
TOKEN = os.environ.get("KB_API_TOKEN", "")
HOST_VAULT = os.environ.get("KB_HOST_VAULT", "")
API_VERSION = "0.3.6"

# ---- v0.3.1 统一入口代理：无 token / WebSocket 请求透传给内网 DeepTutor ----
# KB_PROXY_URL 形如 http://deeptutor:3782（docker gateway 网络），空 = 不代理
PROXY_URL = os.environ.get("KB_PROXY_URL", "")
KEEP_VERSIONS = 50

# ---- v0.3 语义检索（bge-m3，向量缓存只写 .kb_vectors，不碰笔记原文）----
EMBED_URL = os.environ.get("KB_EMBED_URL", "http://192.168.2.60:11434/api/embed")
EMBED_MODEL = os.environ.get("KB_EMBED_MODEL", "bge-m3")
VEC_DIR = None  # 延迟初始化：VAULT / ".kb_vectors"


def _vec_dir():
    global VEC_DIR
    if VEC_DIR is None:
        VEC_DIR = VAULT / ".kb_vectors"
        VEC_DIR.mkdir(parents=True, exist_ok=True)
    return VEC_DIR


def _cache_name(rel_path):
    import hashlib
    return hashlib.md5(rel_path.encode("utf-8")).hexdigest() + ".json"


def _strip_fm(text):
    _, body = parse_fm(text)
    return body


def _chunks(text, size=400):
    """按标题/空行分段，合并到 ~size 字；过长段落硬切。"""
    text = _strip_fm(text)
    paras = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip() and not x.strip().startswith("```")]
    out, buf = [], ""
    for pa in paras:
        if len(pa) > size * 2:
            if buf:
                out.append(buf)
                buf = ""
            for i in range(0, len(pa), size):
                out.append(pa[i:i + size])
            continue
        if len(buf) + len(pa) > size:
            out.append(buf)
            buf = pa
        else:
            buf = (buf + "\n" + pa).strip()
    if buf:
        out.append(buf)
    return out or ([text[:size]] if text else [])


def _embed(texts):
    """调 Ollama /api/embed，返回向量列表。分批防超时。"""
    import urllib.request
    vecs = []
    for i in range(0, len(texts), 32):
        batch = texts[i:i + 32]
        req = urllib.request.Request(
            EMBED_URL,
            data=json.dumps({"model": EMBED_MODEL, "input": batch}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf-8"))
        vecs.extend(data["embeddings"])
    return vecs


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(x * x for x in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def _note_entry(p):
    """计算单条笔记的分块+向量。"""
    try:
        text = p.read_text(encoding="utf-8")
    except Exception:
        return None
    chunks = _chunks(text)
    if not chunks:
        return None
    try:
        vecs = _embed(chunks)
    except Exception:
        return None
    return {
        "path": str(p.relative_to(VAULT)),
        "mtime": p.stat().st_mtime,
        "chunks": [
            {"text": c[:160], "vec": v} for c, v in zip(chunks, vecs)
        ],
    }


def _load_entry(p, rel):
    """读缓存；缺失或过期时重算并落盘（懒更新）。"""
    cf = _vec_dir() / _cache_name(rel)
    mtime = p.stat().st_mtime
    try:
        if cf.exists():
            entry = json.loads(cf.read_text(encoding="utf-8"))
            if entry.get("mtime") == mtime:
                return entry
    except Exception:
        pass
    entry = _note_entry(p)
    if entry:
        try:
            cf.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return entry


def op_reindex():
    """全量重建向量缓存。"""
    notes = all_notes()
    done, fail = 0, []
    for p in notes:
        rel = str(p.relative_to(VAULT))
        entry = _note_entry(p)
        if entry:
            try:
                (_vec_dir() / _cache_name(rel)).write_text(
                    json.dumps(entry, ensure_ascii=False), encoding="utf-8")
                done += 1
            except Exception:
                fail.append(rel)
        else:
            fail.append(rel)
    return {"status": "done", "indexed": done, "total": len(notes), "failed": fail[:20]}


def op_search_semantic(q, top=8):
    """语义检索：查询嵌入 + 全库余弦相似度（懒更新过期缓存）。"""
    if not (q or "").strip():
        return []
    qvec = _embed([q])[0]
    scored = []
    for p in all_notes():
        rel = str(p.relative_to(VAULT))
        entry = _load_entry(p, rel)
        if not entry:
            continue
        best = max((_cosine(qvec, ch["vec"]) for ch in entry["chunks"]), default=0.0)
        scored.append({"path": rel, "score": round(best, 4),
                       "snippet": entry["chunks"][0]["text"]})
    scored.sort(key=lambda x: -x["score"])
    return scored[:max(1, min(int(top), 30))]


def op_audit(fix=None):
    """健康检查：坏双链 / 缺 frontmatter。只读不改。
    v0.3.4 fix=dedup：把指向同名占位双链的坏链批量删除（写前快照），返回每篇修复数。"""
    notes = all_notes()
    stems = {p.stem for p in notes}
    link_pat = re.compile(r"\[\[([^\]|#]+)")
    broken, no_fm = [], []
    fix_targets = set()
    if fix:
        fix_targets = {t.strip() for t in fix.split(",") if t.strip()}
    fixed = []
    for p in notes:
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        rel = str(p.relative_to(VAULT))
        if not text.startswith("---"):
            no_fm.append(rel)
        bad_here = [m.group(1).strip() for m in link_pat.finditer(text)
                    if m.group(1).strip() and m.group(1).strip() not in stems
                    and "/" not in m.group(1).strip()
                    and not m.group(1).strip().startswith("http")]
        for tgt in bad_here:
            broken.append({"from": rel, "target": tgt})
        if fix_targets and bad_here:
            hit = [t for t in bad_here if t in fix_targets]
            if hit:
                backup_note(p)
                new_text = text
                removed = 0
                for t in hit:
                    # 删独占一行/列表项的 [[t]]；内联双链只摘链接保留文字
                    line_pat = re.compile(r"\n?\s*(?:-\s*)?\[\[" + re.escape(t) + r"(?:\|[^\]]*)?\]\]\s*(?=\n|$)")
                    new_text, n1 = line_pat.subn("", new_text)
                    inline_pat = re.compile(r"\s*\[\[" + re.escape(t) + r"(?:\|([^\]]*))?\]\]")
                    def _keep(m):
                        return (" " + m.group(1)) if m.group(1) else ""
                    new_text, n2 = inline_pat.subn(_keep, new_text)
                    removed += n1 + n2
                if removed:
                    p.write_text(new_text, encoding="utf-8")
                    fixed.append({"path": rel, "removed": removed, "targets": hit})
    out = {"notes": len(notes), "broken_links": broken[:100],
           "broken_count": len(broken), "missing_frontmatter": no_fm[:50],
           "missing_fm_count": len(no_fm)}
    if fix_targets:
        out["fix"] = {"mode": fix, "repaired": len(fixed), "details": fixed}
    return out


class AmbiguousNote(Exception):
    """笔记名子串匹配命中多篇时抛出，携带候选列表。"""

    def __init__(self, candidates):
        self.candidates = candidates
        super().__init__("ambiguous note name")


def now_iso():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M")


def slugify(s):
    return re.sub(r'[\\/:*?"<>|]', "", s).strip()


def all_notes():
    if not VAULT.exists():
        return []
    # 排除点开头目录（.obsidian/.kb_versions 等系统目录），避免快照被当作笔记
    return sorted(
        p for p in VAULT.rglob("*.md")
        if not any(part.startswith(".") for part in p.relative_to(VAULT).parts)
    )


def find_note(name):
    """精确名优先；子串匹配单命中直接采用，多命中抛 AmbiguousNote。"""
    nl = name.lower().replace(".md", "").strip()
    exact = [p for p in all_notes() if p.stem.lower() == nl]
    if exact:
        return exact[0]
    subs = [p for p in all_notes() if nl and nl in p.stem.lower()]
    if len(subs) == 1:
        return subs[0]
    if len(subs) > 1:
        raise AmbiguousNote([str(p.relative_to(VAULT)) for p in subs])
    return None


def find_note_or_candidates(name):
    """返回 (note, None) 或 (None, candidates)。"""
    try:
        return find_note(name), None
    except AmbiguousNote as e:
        return None, e.candidates


def resolve_dir(subdir):
    """校验子目录在 vault 内，防路径穿越；非法返回 None。"""
    if not subdir:
        return VAULT
    try:
        target = (VAULT / subdir).resolve()
        if not target.is_relative_to(VAULT.resolve()):
            return None
        return target
    except (ValueError, OSError):
        return None


def parse_fm(text):
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.DOTALL)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip()
    return fm, m.group(2)


def parse_fm_stacked(text):
    """v0.3.3 根治 frontmatter 堆叠：剥离头部多层 --- 块逐层合并（上层=新值优先）。
    旧 bug 场景：客户端全量 content 把带旧 frontmatter 的原文传回，服务端再包一层 → 套娃。
    每层之间允许任意空行；正文第一行若恰为 --- 分隔线会被误吞（body 内罕见，可接受）。"""
    layers = []
    body = text.lstrip("\ufeff\r\n")
    for _ in range(16):  # 防御上限，正常最多 2 层
        m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", body, re.DOTALL)
        if not m:
            break
        fm = {}
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith((" ", "-")):
                k, _, v = line.partition(":")
                fm[k.strip()] = v.strip()
        if not fm:
            break
        layers.append(fm)
        body = m.group(2).lstrip("\r\n")
    merged = {}
    for fm in reversed(layers):  # 底层先入，顶层覆盖
        merged.update(fm)
    return merged, body, len(layers)


def build_fm(meta):
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in meta.items()) + "\n---"


def backup_note(p):
    """覆盖写之前快照原文到 .kb_versions/<笔记名>/，保留最近 KEEP_VERSIONS 份。"""
    try:
        vdir = VAULT / ".kb_versions" / p.stem
        vdir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(p, vdir / f"{ts}.md")
        versions = sorted(vdir.glob("*.md"))
        for old in versions[:-KEEP_VERSIONS]:
            old.unlink(missing_ok=True)
    except Exception:
        pass  # 备份失败不阻断主流程


def op_list():
    return [{"path": str(p.relative_to(VAULT)), "title": p.stem} for p in all_notes()]


def op_search(q):
    """v0.3.4 多词 AND：空格分词，命中笔记需含全部词（字面精查 vid/专名场景）。
    v0.3.6 按笔记去重：每篇最多一条记录（含前 5 个命中行），不再同笔记逐行重复。"""
    terms = [w.lower() for w in (q or "").split() if w]
    if not terms:
        return []
    hits = []
    for p in all_notes():
        try:
            text = p.read_text(encoding="utf-8").lower()
        except Exception:
            continue
        if not all(t in p.stem.lower() or t in text for t in terms):
            continue
        lines = []
        for i, line in enumerate(text.splitlines(), 1):
            if len(lines) >= 5:
                break
            if any(t in line for t in terms):
                lines.append({"line": i, "text": line.strip()[:140]})
        hits.append({"path": str(p.relative_to(VAULT)), "matches": lines})
    return hits


def op_show(name):
    p, candidates = find_note_or_candidates(name)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates}
    if not p:
        return {"error": "not found"}
    return {"path": str(p.relative_to(VAULT)), "content": p.read_text(encoding="utf-8")}


def op_add(title, content, tags, links, subdir, source, author):
    title = title or "未命名"
    fname = slugify(title) + ".md"
    target_dir = resolve_dir(subdir)
    if target_dir is None:
        return {"error": "bad dir", "hint": f"dir 越界：仅允许 vault 内子目录（收到 {subdir!r}）"}
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / fname
    if target.exists():
        return {"error": "exists", "path": str(target.relative_to(VAULT))}
    author = author or os.environ.get("KB_AUTHOR", "用户")
    meta = {
        "title": title,
        "created": now_iso(),
        "updated": now_iso(),
        "author": author,
        "tags": f"[{tags}]" if tags else "[]",
        "source": source or "对话抽取(经AI整理)",
        "status": "active",
    }
    body = content or f"# {title}\n\n（待补充）\n"
    # v0.3.3：content 自带 frontmatter 时剥离合并，杜绝创建即套娃
    if body.lstrip().startswith("---"):
        cfm, body, _ = parse_fm_stacked(body.lstrip())
        for k, v in cfm.items():
            meta.setdefault(k, v)
    if links:
        link_list = "\n".join(f"- [[{l.strip()}]]" for l in links.split(",") if l.strip())
        body += f"\n\n## 相关\n{link_list}\n"
    out = build_fm(meta) + "\n\n" + body
    target.write_text(out, encoding="utf-8")
    return {"status": "created", "path": str(target.relative_to(VAULT)), "author": author}


def op_update(name, content, append, by, expected_updated=None):
    p, candidates = find_note_or_candidates(name)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates}
    if not p:
        return {"error": "not found"}
    text = p.read_text(encoding="utf-8")
    fm, body, _ = parse_fm_stacked(text)  # v0.3.3：读时自动剥历史堆叠层
    # 乐观锁：客户端携带 expected_updated 时校验版本，防止并发覆盖丢失改动
    if expected_updated and (fm.get("updated", "") or "") != expected_updated:
        return {
            "error": "conflict",
            "expected_updated": expected_updated,
            "current_updated": fm.get("updated", ""),
            "hint": "该笔记在读取后被其他会话修改过。请重新 show 获取最新内容再改；确认要覆盖时用 kb_ops update --force。",
        }
    backup_note(p)
    if content:
        cfm, cbody, _ = parse_fm_stacked(content)  # v0.3.3：content 自带 frontmatter 时剥离，键值仅补缺
        body = cbody
        for k, v in cfm.items():
            fm.setdefault(k, v)
    if append:
        body = body.rstrip() + "\n\n" + append + "\n"
    fm["updated"] = now_iso()
    if by:
        existing = fm.get("contributors", "").strip("[]")
        clist = [x.strip() for x in existing.split(",") if x.strip()]
        if by not in clist:
            clist.append(by)
        fm["contributors"] = "[" + ", ".join(clist) + "]"
    p.write_text(build_fm(fm) + "\n\n" + body, encoding="utf-8")
    return {"status": "updated", "updated": fm["updated"], "contributors": fm.get("contributors")}


def op_repair(name):
    """v0.3.3：修复历史 frontmatter 堆叠笔记（剥多层→合并为单层重写，写前快照）。"""
    p, candidates = find_note_or_candidates(name)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates}
    if not p:
        return {"error": "not found"}
    text = p.read_text(encoding="utf-8")
    fm, body, depth = parse_fm_stacked(text)
    # repair 额外清扫滚进正文的旧 fm 块：仅当块内全部是 k: v 行才删，绝不碰正文与分隔线
    def _strip_body_fm(s):
        pat = re.compile(r"\n+---\r?\n((?:[^\n]*:[^\n]*\n)+)---\r?\n?", re.DOTALL if False else 0)
        prev = None
        while prev != s:
            prev = s
            m = pat.search(s)
            if not m:
                break
            lines = [l for l in m.group(1).splitlines() if l.strip()]
            if lines and all((":" in l) and not l.startswith((" ", "-")) for l in lines):
                s = s[:m.start()] + "\n" + s[m.end():]
            else:
                break
        return s
    body = _strip_body_fm(body)
    if depth <= 1:
        return {"status": "clean", "path": str(p.relative_to(VAULT)), "layers": max(depth, 1)}
    backup_note(p)
    fm.setdefault("updated", now_iso())
    p.write_text(build_fm(fm) + "\n\n" + body, encoding="utf-8")
    return {"status": "repaired", "path": str(p.relative_to(VAULT)), "layers": depth}


def op_link(src, dst):
    s, candidates = find_note_or_candidates(src)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates, "field": "src"}
    if not s:
        return {"error": "src not found"}
    d, candidates = find_note_or_candidates(dst)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates, "field": "dst"}
    if not d:
        return {"error": "dst not found"}
    text = s.read_text(encoding="utf-8")
    line = f"- [[{d.stem}]]"
    if line in text:
        return {"status": "exists"}
    backup_note(s)
    if "## 相关" in text:
        text = text.replace("## 相关", f"## 相关\n{line}", 1)
    else:
        text = text.rstrip() + f"\n\n## 相关\n{line}\n"
    s.write_text(text, encoding="utf-8")
    return {"status": "linked", "src": s.stem, "dst": d.stem}


def op_backlinks(name):
    target, candidates = find_note_or_candidates(name)
    if candidates:
        return {"error": "ambiguous", "candidates": candidates}
    if not target:
        return {"error": "not found"}
    stem = target.stem
    pat = re.compile(r"\[\[" + re.escape(stem) + r"(\|[^\]]+)?\]\]", re.IGNORECASE)
    found = []
    for p in all_notes():
        if p == target:
            continue
        try:
            if pat.search(p.read_text(encoding="utf-8")):
                found.append(str(p.relative_to(VAULT)))
        except Exception:
            pass
    return {"note": stem, "backlinks": found}


def op_dedup(q):
    q = (q or "").lower()
    res = []
    for p in all_notes():
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        score = sum(1 for kw in q.split() if kw and (kw in p.stem.lower() or kw in text.lower()))
        if score > 0:
            res.append({"path": str(p.relative_to(VAULT)), "score": score})
    return res


def health_payload():
    info = {
        "status": "ok",
        "vault": str(VAULT),
        "notes": len(all_notes()),
        "version": API_VERSION,
    }
    try:
        info["uid"] = os.geteuid()  # 仅类 Unix（容器）环境存在
    except AttributeError:
        pass
    if HOST_VAULT:
        info["host_vault"] = HOST_VAULT
    return info


def err_payload(e):
    if isinstance(e, PermissionError):
        return {
            "error": str(e),
            "hint": "Errno 13：容器 uid 与文件属主不一致。检查 compose 的 user 与文件属主(ls -ln)是否一致，"
                    "或 docker exec <容器> chmod 放开属主为自己的文件。",
        }
    return {"error": str(e)}


class Handler(BaseHTTPRequestHandler):
    # ---- v0.3.2 统一鉴权 + 分流：
    #   X-API-Token 头命中 → vault 本体；?token=/Cookie kb_token 命中 → 透传 DeepTutor；否则 401
    def _has_header_token(self):
        return TOKEN and self.headers.get("X-API-Token") == TOKEN

    def _token_ok(self):
        if self._has_header_token():
            return True
        if not TOKEN:
            return True
        q = parse_qs(urlparse(self.path).query)
        if q.get("token", [""])[0] == TOKEN:
            return True
        return f"kb_token={TOKEN}" in (self.headers.get("Cookie") or "")

    def _deny(self):
        self.send_response(401)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("WWW-Authenticate", "Token realm=\"knowledge-vault\"")
        self.end_headers()
        self.wfile.write(json.dumps({"error": "unauthorized",
            "hint": "带 X-API-Token 头，或在浏览器地址后附 ?token=<KEY> 首访"}).encode("utf-8"))

    def _wants_proxy(self):
        """v0.3.5 反转为白名单：vault 已知端点归本体，其余全部透传 DeepTutor。
        修复 Cookie 凭证 GET /show /list 被误代理的问题（鉴权与分流解耦）。"""
        if not PROXY_URL:
            return False
        path = urlparse(self.path).path
        VAULT_PATHS = {"/health", "/list", "/show", "/search", "/search_semantic",
                       "/add", "/update", "/link", "/repair", "/audit",
                       "/backlinks", "/dedup", "/reindex"}
        return path not in VAULT_PATHS

    def _proxy_target(self):
        u = urlparse(PROXY_URL)
        return u.hostname, u.port or 80

    def _proxy_http(self):
        """无 token 的普通 HTTP 请求 → 转发 DeepTutor 并回流响应。"""
        host, port = self._proxy_target()
        n = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(n) if n else None
        fwd = {}
        for k, v in self.headers.items():
            if k.lower() in ("host", "connection", "content-length"):
                continue
            fwd[k] = v
        fwd["Host"] = f"{host}:{port}"
        req = urllib.request.Request(f"http://{host}:{port}{urlquote(self.path, safe='/%?&=:[]@,$!\'()*+;~-._')}", data=body,
                                     headers=fwd, method=self.command)
        try:
            resp = urllib.request.urlopen(req, timeout=600)
            status, rheaders, rstream = resp.status, resp.headers, resp
        except urllib.error.HTTPError as e:
            status, rheaders, rstream = e.code, e.headers, e
        except Exception as e:
            self._send(502, {"error": f"proxy: {e}"})
            return
        self.send_response(status)
        # ?token= 首访成功 → 种 Cookie，后续请求免带 token
        q = parse_qs(urlparse(self.path).query)
        if q.get("token", [""])[0] == TOKEN:
            self.send_header("Set-Cookie", f"kb_token={TOKEN}; Path=/; Max-Age=31536000; SameSite=Lax; HttpOnly")
        for k, v in rheaders.items():
            if k.lower() in ("transfer-encoding", "connection", "server", "date"):
                continue
            self.send_header(k, v)
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            while True:
                chunk = rstream.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
        except Exception:
            pass

    def _proxy_ws(self):
        """WebSocket 升级请求 → 裸 socket 双向隧道。"""
        host, port = self._proxy_target()
        try:
            up = socket.create_connection((host, port), timeout=10)
        except Exception as e:
            self._send(502, {"error": f"proxy ws: {e}"})
            return
        raw = (self.requestline + "\r\n").encode("latin-1")
        for k, v in self.headers.items():
            if k.lower() == "host":
                v = f"{host}:{port}"
            raw += f"{k}: {v}\r\n".encode("latin-1")
        raw += b"\r\n"
        try:
            up.sendall(raw)
            up.settimeout(None)
            import threading
            def pump(src, dst):
                try:
                    while True:
                        d = src.recv(65536)
                        if not d:
                            break
                        dst.sendall(d)
                except Exception:
                    pass
                try:
                    dst.shutdown(socket.SHUT_WR)
                except Exception:
                    pass
            t = threading.Thread(target=pump, args=(self.connection, up), daemon=True)
            t.start()
            pump(up, self.connection)
            t.join(timeout=5)
        finally:
            try:
                up.close()
            except Exception:
                pass
            try:
                self.connection.close()
            except Exception:
                pass

    def _auth(self):
        if TOKEN and self.headers.get("X-API-Token") != TOKEN:
            self._send(401, {"error": "unauthorized"})
            return False
        return True

    def _send(self, code, obj):
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if not self._token_ok():
            return self._deny()
        if (self.headers.get("Upgrade") or "").lower() == "websocket" and self._wants_proxy():
            return self._proxy_ws()
        if self._wants_proxy():
            return self._proxy_http()
        p = urlparse(self.path)
        q = parse_qs(p.query)
        try:
            if p.path == "/health":
                self._send(200, health_payload())
            elif p.path == "/list":
                self._send(200, op_list())
            elif p.path == "/search":
                self._send(200, op_search(q.get("q", [""])[0]))
            elif p.path == "/show":
                self._send(200, op_show(q.get("name", [""])[0]))
            elif p.path == "/backlinks":
                self._send(200, op_backlinks(q.get("name", [""])[0]))
            elif p.path == "/dedup":
                self._send(200, op_dedup(q.get("q", [""])[0]))
            elif p.path == "/search_semantic":
                self._send(200, op_search_semantic(q.get("q", [""])[0], q.get("top", ["8"])[0]))
            elif p.path == "/reindex":
                self._send(200, op_reindex())
            elif p.path == "/audit":
                self._send(200, op_audit(q.get("fix", [None])[0]))
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, err_payload(e))

    def do_POST(self):
        if not self._token_ok():
            return self._deny()
        # v0.3.4：已知 vault 写路径不走透传（Cookie 凭证用户 POST /add 不再被误代理到 DeepTutor 产生 502）
        if urlparse(self.path).path in ("/add", "/update", "/link", "/repair"):
            pass
        elif self._wants_proxy():
            return self._proxy_http()
        p = urlparse(self.path)
        b = self._body()
        try:
            if p.path == "/add":
                self._send(200, op_add(b.get("title"), b.get("content"), b.get("tags"), b.get("links"), b.get("dir"), b.get("source"), b.get("author")))
            elif p.path == "/update":
                self._send(200, op_update(b.get("name"), b.get("content"), b.get("append"), b.get("by"), b.get("expected_updated")))
            elif p.path == "/link":
                self._send(200, op_link(b.get("src"), b.get("dst")))
            elif p.path == "/repair":
                self._send(200, op_repair(b.get("name")))
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(500, err_payload(e))

    # 其余方法（PUT/DELETE/PATCH 等）全部归 DeepTutor，vault API 未用到
    def do_PUT(self):
        return self._proxy_http() if self._token_ok() else self._deny()

    def do_DELETE(self):
        return self._proxy_http() if self._token_ok() else self._deny()

    def do_PATCH(self):
        return self._proxy_http() if self._token_ok() else self._deny()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if not TOKEN:
        print("⚠️  KB_API_TOKEN 未设，API 无鉴权裸奔！强烈建议 setx KB_API_TOKEN \"<随机串>\"")
    print(f"vault_api 启动 v{API_VERSION}: vault={VAULT}  端口={PORT}  笔记={len(all_notes())}  鉴权={'on' if TOKEN else 'OFF'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
