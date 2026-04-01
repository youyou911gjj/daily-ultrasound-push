# -*- coding: utf-8 -*-
"""
Daily Ultrasound Literature Push (v2 - 带摘要翻译版)
- 每天自动从 PubMed 检索最新超声相关文献
- 用 EFetch 获取英文摘要
- 用 MyMemory 免费翻译 API 将摘要翻译为中文
- 生成格式与手工整理版完全一致的推送内容
- 通过 Server酱 推送到微信服务号
"""
import urllib.request
import urllib.parse
import os
import sys
import json
import time
import re
from datetime import datetime, timedelta

# ─── 配置 ───
SENDKEY = os.environ.get("SCT_SENDKEY")
if not SENDKEY:
    print("ERROR: SCT_SENDKEY 环境变量未设置")
    sys.exit(1)

# 北京时区（UTC+8）
today_bj = datetime.utcnow() + timedelta(hours=8)
DATE_STR = today_bj.strftime("%Y-%m-%d")
TITLE = f"超声前沿文献日报 {DATE_STR}"

# ─── PubMed API ───
PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HEADERS = {
    "User-Agent": "DailyUltrasoundLitBot/2.0 (github-actions)",
}

# MyMemory 翻译 API（免费，每天5万字）
MYMEMORY_URL = "https://api.mymemory.translated.net/get"

QUERIES = [
    ("超声+神经调控", "ultrasound AND neuromodulation"),
    ("超声+心脏",     "ultrasound AND (heart OR cardiac)"),
]

# ─── 期刊影响因子表 ───
JOURNAL_IF = {
    "nature": 58.6,
    "science": 50.5,
    "cell": 45.5,
    "the lancet": 98.4,
    "lancet oncology": 41.6,
    "lancet neurology": 40.0,
    "nejm": 158.5,
    "new england journal of medicine": 158.5,
    "jama": 63.2,
    "bmj": 93.6,
    "nature medicine": 64.5,
    "nature neuroscience": 21.2,
    "nature communications": 16.6,
    "nature biomedical engineering": 26.8,
    "nature methods": 36.1,
    "science translational medicine": 15.8,
    "science advances": 11.7,
    "biological psychiatry": 9.6,
    "brain stimulation": 7.7,
    "jacc": 21.7,
    "jacc cardiovascular imaging": 14.0,
    "journal of the american college of cardiology": 21.7,
    "circulation": 35.5,
    "european heart journal": 35.0,
    "european heart journal digital health": 7.6,
    "jama cardiology": 24.8,
    "jama internal medicine": 23.3,
    "biomaterials": 12.5,
    "advanced science": 14.3,
    "ultrasound in medicine and biology": 3.9,
    "ultrasonics": 3.8,
    "neuroimage": 4.5,
    "journal of neuroscience": 5.0,
    "frontiers in neuroscience": 3.2,
    "ieee transactions": 5.0,
    "current problems in cardiology": 4.2,
    "journal of neuroengineering and rehabilitation": 5.2,
    "plos one": 3.7,
    "scientific reports": 3.8,
    "bmj case reports": 1.6,
}

def get_if(journal_name: str) -> float:
    """根据期刊名模糊匹配影响因子"""
    name_lower = journal_name.lower().strip()
    if name_lower in JOURNAL_IF:
        return JOURNAL_IF[name_lower]
    for key, val in JOURNAL_IF.items():
        if key in name_lower:
            return val
    return 0.0

def fetch_url(url: str, post_data: bytes = None, extra_headers: dict = None):
    """通用 HTTP 请求"""
    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=post_data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8")
    except Exception as e:
        print(f"  请求失败: {e}")
        return None

def fetch_json(url: str):
    raw = fetch_url(url)
    if raw:
        try:
            return json.loads(raw)
        except Exception:
            return None
    return None

def search_pubmed(query: str, retmax: int = 20) -> list:
    """ESearch：返回 PMIDs 列表（最近180天）"""
    cutoff = (datetime.utcnow() - timedelta(days=180)).strftime("%Y/%m/%d")
    maxdate = datetime.utcnow().strftime("%Y/%m/%d")
    params = urllib.parse.urlencode({
        "db": "pubmed",
        "term": query,
        "retmax": retmax,
        "sort": "pub_date",
        "datetype": "pdat",
        "mindate": cutoff,
        "maxdate": maxdate,
        "retmode": "json",
    })
    data = fetch_json(f"{PUBMED_BASE}/esearch.fcgi?{params}")
    if data and "esearchresult" in data:
        ids = data["esearchresult"].get("idlist", [])
        print(f"  '{query}' → {len(ids)} 篇")
        return ids
    return []

def fetch_summaries(pmids: list) -> dict:
    """ESummary：获取标题/期刊/DOI等元数据，返回 {pmid: article_dict}"""
    if not pmids:
        return {}
    params = urllib.parse.urlencode({
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json",
    })
    data = fetch_json(f"{PUBMED_BASE}/esummary.fcgi?{params}")
    result = {}
    if data and "result" in data:
        for pmid in pmids:
            if pmid in data["result"]:
                result[pmid] = data["result"][pmid]
    return result

def fetch_abstracts_xml(pmids: list) -> dict:
    """EFetch：批量获取英文摘要，返回 {pmid: abstract_text}"""
    if not pmids:
        return {}
    params = urllib.parse.urlencode({
        "db": "pubmed",
        "id": ",".join(pmids),
        "rettype": "abstract",
        "retmode": "xml",
    })
    raw = fetch_url(f"{PUBMED_BASE}/efetch.fcgi?{params}")
    if not raw:
        return {}

    result = {}
    # 逐篇解析：提取 PMID 和 AbstractText
    # 简单正则解析，避免引入 xml 库（GitHub Actions 环境一般有，但保险起见）
    articles_blocks = re.split(r'<PubmedArticle>', raw)[1:]  # 第一个是头部，跳过
    for block in articles_blocks:
        # 提取 PMID
        pmid_match = re.search(r'<PMID[^>]*>(\d+)</PMID>', block)
        if not pmid_match:
            continue
        pmid = pmid_match.group(1)

        # 提取 AbstractText（可能有多段，用空格拼接）
        abstract_texts = re.findall(r'<AbstractText[^>]*>([^<]+)</AbstractText>', block)
        if abstract_texts:
            abstract = " ".join(abstract_texts).strip()
            result[pmid] = abstract

    print(f"  获取到摘要 {len(result)} 篇")
    return result

def translate_to_chinese(text: str, max_retries: int = 3) -> str:
    """
    用 MyMemory 免费翻译 API 将英文翻译为中文。
    MyMemory 限制：每次最多 500 字符（免费版），超出则分段翻译。
    """
    if not text:
        return ""

    # 分段翻译（每段不超过 480 字符，留一点余量）
    MAX_CHUNK = 480
    # 按句子分割（保留句号）
    sentences = re.split(r'(?<=[.!?]) +', text)
    chunks = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= MAX_CHUNK:
            current = (current + " " + sent).strip()
        else:
            if current:
                chunks.append(current)
            current = sent
    if current:
        chunks.append(current)

    translated_parts = []
    for chunk in chunks:
        for attempt in range(max_retries):
            params = urllib.parse.urlencode({
                "q": chunk,
                "langpair": "en|zh",
                "de": "dailyultrasound@github.actions",  # 可选标识，增加配额
            })
            url = f"{MYMEMORY_URL}?{params}"
            raw = fetch_url(url)
            if raw:
                try:
                    data = json.loads(raw)
                    translated = data.get("responseData", {}).get("translatedText", "")
                    if translated and "MYMEMORY WARNING" not in translated:
                        translated_parts.append(translated)
                        break
                    else:
                        # 配额耗尽或错误，等一下重试
                        time.sleep(2)
                except Exception:
                    pass
            time.sleep(1)
        else:
            # 翻译失败，保留原文
            translated_parts.append(chunk)
        time.sleep(0.5)  # 避免触发频率限制

    return "".join(translated_parts)

def translate_title(title: str) -> str:
    """翻译标题，失败时返回空字符串"""
    zh = translate_to_chinese(title)
    return zh if zh != title else ""

def get_doi(article: dict) -> str:
    for aid in article.get("articleids", []):
        if aid.get("idtype") == "doi":
            return aid.get("value", "")
    return ""

def get_journal(article: dict) -> str:
    src = article.get("source", "")
    return src if isinstance(src, str) else (src[0] if src else "Unknown")

def build_content(all_articles_with_abstracts: list) -> str:
    """
    生成推送正文（Markdown），格式：
    ### N. 英文标题（中文译题）
    **期刊**：XXX（IF: X.X）
    **DOI**：[点击查看](...)
    **PubMed**：[点击查看](...)
    **摘要**：中文摘要...
    """
    lines = []
    article_num = 1
    category_labels = [q[0] for q in QUERIES]

    for cat_idx, label in enumerate(category_labels):
        lines.append(f"## 【{label}】\n")
        articles_data = all_articles_with_abstracts[cat_idx] if cat_idx < len(all_articles_with_abstracts) else []

        # 按 IF 降序，取前5篇
        articles_data.sort(key=lambda a: get_if(get_journal(a["summary"])), reverse=True)

        if not articles_data:
            lines.append("（今日暂无相关文献）\n")
            continue

        for item in articles_data[:5]:
            art     = item["summary"]
            abstract_en = item.get("abstract_en", "")
            abstract_zh = item.get("abstract_zh", "")

            title   = art.get("title", "Unknown Title").rstrip(".")
            pmid    = art.get("uid", "")
            journal = get_journal(art)
            doi     = get_doi(art)
            if_val  = get_if(journal)

            title_zh = item.get("title_zh", "")

            # 标题行
            if title_zh and title_zh != title:
                lines.append(f"### {article_num}. {title}（{title_zh}）\n")
            else:
                lines.append(f"### {article_num}. {title}\n")

            # 期刊
            if_str = f"（IF: {if_val}）" if if_val > 0 else ""
            lines.append(f"**期刊**：{journal}{if_str}")

            # DOI
            if doi:
                lines.append(f"**DOI**：[点击查看](https://doi.org/{doi})")

            # PubMed
            if pmid:
                lines.append(f"**PubMed**：[点击查看](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)")

            lines.append("")

            # 摘要（优先中文，无中文则用英文）
            if abstract_zh:
                lines.append(f"**摘要**：{abstract_zh}")
            elif abstract_en:
                lines.append(f"**摘要（英文）**：{abstract_en}")
            else:
                lines.append("**摘要**：（暂无摘要，请点击 PubMed 链接查看原文）")

            lines.append("")
            lines.append("---")
            lines.append("")
            article_num += 1

    lines.append(f"以上为 {DATE_STR} 的最新文献推送，祝科研顺利！")
    return "\n".join(lines)

def push_to_sct(title: str, content: str) -> bool:
    """POST 方式推送到 Server酱"""
    url = f"https://sctapi.ftqq.com/{SENDKEY}.send"
    data = urllib.parse.urlencode({"title": title, "desp": content}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            if result.get("code") == 0:
                print(f"推送成功！pushid={result['data'].get('pushid')}")
                return True
            else:
                print(f"推送失败：{result.get('message')}")
                return False
    except Exception as e:
        print(f"推送异常：{e}")
        return False

def main():
    print(f"{'='*50}")
    print(f"超声文献日报  {DATE_STR}  (v2 带摘要翻译)")
    print(f"{'='*50}\n")

    all_articles_with_abstracts = []

    for label, query in QUERIES:
        print(f"\n[Step 1] 检索 [{label}]：{query}")
        pmids = search_pubmed(query, retmax=20)
        if not pmids:
            all_articles_with_abstracts.append([])
            continue

        print(f"[Step 2] 获取元数据（标题/期刊/DOI）...")
        summaries = fetch_summaries(pmids)

        # 先按 IF 排序，只对前5篇获取摘要和翻译（节省 API 配额）
        articles_sorted = []
        for pmid in pmids:
            if pmid in summaries:
                articles_sorted.append(summaries[pmid])
        articles_sorted.sort(key=lambda a: get_if(get_journal(a)), reverse=True)
        top5 = articles_sorted[:5]
        top5_pmids = [a.get("uid", "") for a in top5]

        print(f"[Step 3] 获取英文摘要（EFetch）...")
        abstracts = fetch_abstracts_xml(top5_pmids)

        print(f"[Step 4] 翻译标题和摘要...")
        items = []
        for art in top5:
            pmid = art.get("uid", "")
            title_en = art.get("title", "").rstrip(".")
            abstract_en = abstracts.get(pmid, "")

            # 翻译标题
            print(f"  翻译标题：{title_en[:60]}...")
            title_zh = translate_title(title_en)

            # 翻译摘要
            abstract_zh = ""
            if abstract_en:
                print(f"  翻译摘要（{len(abstract_en)} 字符）...")
                abstract_zh = translate_to_chinese(abstract_en)

            items.append({
                "summary": art,
                "abstract_en": abstract_en,
                "abstract_zh": abstract_zh,
                "title_zh": title_zh,
            })

        all_articles_with_abstracts.append(items)
        # 两个分类之间稍作停顿，避免翻译 API 频率限制
        time.sleep(2)

    print("\n[Step 5] 生成推送正文...")
    content = build_content(all_articles_with_abstracts)

    # 保存本地备份（GitHub Actions artifact 用）
    local_file = f"literature_push_{DATE_STR}.md"
    with open(local_file, "w", encoding="utf-8") as f:
        f.write(f"# {TITLE}\n\n{content}")
    print(f"本地文件已保存：{local_file}")

    print("\n[Step 6] 推送到 Server酱...")
    if not push_to_sct(TITLE, content):
        sys.exit(1)
    print("完成！")

if __name__ == "__main__":
    main()
