# -*- coding: utf-8 -*-
"""
格式测试脚本 - 验证 EFetch + MyMemory 翻译效果
运行方式: python test_format.py
"""
import urllib.request
import urllib.parse
import json
import re
import time

PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HEADERS = {"User-Agent": "DailyUltrasoundLitBot/2.0 (test)"}

def fetch_url(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")

def translate(text, max_len=400):
    chunk = text[:max_len]
    params = urllib.parse.urlencode({"q": chunk, "langpair": "en|zh"})
    data = json.loads(fetch_url(f"https://api.mymemory.translated.net/get?{params}"))
    result = data["responseData"]["translatedText"]
    if "MYMEMORY WARNING" in result:
        return "(翻译配额已耗尽，请稍后重试)"
    return result

print("=" * 60)
print("测试 EFetch + MyMemory 翻译效果")
print("=" * 60)

# Step 1: ESearch
print("\n[1] ESearch: 搜索 'ultrasound AND neuromodulation'")
params = urllib.parse.urlencode({
    "db": "pubmed", "term": "ultrasound AND neuromodulation",
    "retmax": 3, "retmode": "json"
})
data = json.loads(fetch_url(f"{PUBMED_BASE}/esearch.fcgi?{params}"))
pmids = data["esearchresult"]["idlist"]
print(f"    找到 {len(pmids)} 篇，取前3篇: {pmids}")

# Step 2: ESummary
print("\n[2] ESummary: 获取标题/期刊")
params2 = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(pmids), "retmode": "json"})
data2 = json.loads(fetch_url(f"{PUBMED_BASE}/esummary.fcgi?{params2}"))

# Step 3: EFetch
print("\n[3] EFetch: 获取英文摘要")
params3 = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(pmids), "rettype": "abstract", "retmode": "xml"})
xml = fetch_url(f"{PUBMED_BASE}/efetch.fcgi?{params3}")
# 解析摘要
abstract_map = {}
for block in re.split(r"<PubmedArticle>", xml)[1:]:
    pmid_m = re.search(r"<PMID[^>]*>(\d+)</PMID>", block)
    if pmid_m:
        pmid = pmid_m.group(1)
        texts = re.findall(r"<AbstractText[^>]*>([^<]+)</AbstractText>", block)
        abstract_map[pmid] = " ".join(texts).strip()
print(f"    获取到摘要 {len(abstract_map)} 篇")

# Step 4: 翻译 + 格式输出
print("\n[4] 翻译 + 格式预览（只处理第1篇）\n")
pmid = pmids[0]
art = data2["result"].get(pmid, {})
title_en = art.get("title", "").rstrip(".")
journal = art.get("source", "Unknown")
abstract_en = abstract_map.get(pmid, "")

# DOI
doi = ""
for aid in art.get("articleids", []):
    if aid.get("idtype") == "doi":
        doi = aid.get("value", "")

print(f"英文标题: {title_en[:80]}...")
print(f"期刊: {journal}")
print(f"摘要长度: {len(abstract_en)} 字符")
print()

print("翻译标题中...")
title_zh = translate(title_en[:200])
time.sleep(1)
print("翻译摘要中...")
abstract_zh = translate(abstract_en[:480])

print()
print("=" * 60)
print("输出格式预览:")
print("=" * 60)
print(f"### 1. {title_en}")
print(f"       （{title_zh}）")
print()
print(f"**期刊**：{journal}")
if doi:
    print(f"**DOI**：[点击查看](https://doi.org/{doi})")
print(f"**PubMed**：[点击查看](https://pubmed.ncbi.nlm.nih.gov/{pmid}/)")
print()
print(f"**摘要**：{abstract_zh}")
print()
print("=" * 60)
print("测试完成！格式符合预期则脚本可以正常使用。")
