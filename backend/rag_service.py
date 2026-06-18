#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 服务实现，基于本地 embedding 模型和阿里云 Qwen-Plus API
支持按【】标题分块，自动去重，可配置分块参数
"""
import json

import os
import re
import time
from typing import List, Dict, Any, Optional, Tuple
import requests
import PyPDF2
import docx
import chromadb
from chromadb.config import Settings
import logging
import jieba
from rank_bm25 import BM25Okapi

from embedding_provider import get_embedding

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class RAGService:
    """RAG 服务类"""

    def __init__(self, api_key: str, chroma_persist_dir: str = "./chroma_data",
                 collection_name: str = "scenic_knowledge",
                 chunk_size: int = 800,          # 块大小（字符数），增大以保留完整上下文
                 overlap: int = 150,             # 重叠大小
                 default_top_k: int = 8):        # 默认检索数量
        """
        初始化 RAG 服务
        """
        self.api_key = api_key
        self.api_base = os.environ.get("LLM_API_BASE", "https://api.deepseek.com/v1")
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.default_top_k = default_top_k

        self.chroma_client = chromadb.PersistentClient(
            path=chroma_persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )

        try:
            self.collection = self.chroma_client.get_collection(name=collection_name)
            logger.info(f"已加载现有集合: {collection_name}")
        except Exception:
            logger.info(f"创建新集合: {collection_name}")
            self.collection = self.chroma_client.create_collection(
                name=collection_name,
                metadata={"description": "灵山胜境知识库"}
            )

        # BM25 索引（中文分词用 jieba）
        self.bm25_index = None
        self.bm25_documents = []
        self._bm25_tokens = {}   # chunk_id → tokenized tokens（增量更新缓存）
        self._bm25_texts = {}    # chunk_id → raw text（增量更新缓存）
        self._build_bm25_index()

    # ================== 分块策略（优先按【】标题分块） ==================
    def chunk_text(self, text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
        """
        智能分块：优先按【】标题分隔，若无标题则按段落，最后回退到固定大小切分
        """
        if not text:
            return []

        # 使用实例参数或传入参数
        if chunk_size is None:
            chunk_size = self.chunk_size
        if overlap is None:
            overlap = self.overlap

        # 1. 按【】标题分块
        pattern = r'(\【[^\】]+\】.*?)(?=\n\【|$)'
        blocks = re.findall(pattern, text, re.DOTALL)
        if blocks:
            cleaned = []
            for block in blocks:
                block = block.strip()
                if not block:
                    continue
                # 1.5 路线类内容二次切分：按 "XXX路线（X小时" 拆分
                sub_blocks = re.split(r'\n(?=\S+路线（\d)', block)
                if len(sub_blocks) > 1:
                    logger.info(f"路线子分块: 1 → {len(sub_blocks)} 块")
                for sb in sub_blocks:
                    sb = sb.strip()
                    if sb:
                        cleaned.append(sb)
            logger.info(f"按【】标题分块完成，共 {len(cleaned)} 块")
            return cleaned

        # 2. 按段落分块（空行分隔）
        paragraphs = re.split(r'\n\s*\n', text)
        para_blocks = [p.strip() for p in paragraphs if p.strip()]
        if para_blocks:
            logger.info(f"按段落分块完成，共 {len(para_blocks)} 块")
            return para_blocks

        # 3. 回退到固定大小切分
        return self._fallback_chunk_text(text, chunk_size, overlap)

    def _fallback_chunk_text(self, text: str, chunk_size: int, overlap: int) -> List[str]:
        """固定大小分块（原逻辑）"""
        sentence_endings = r'[。！？.!?；;\n]+'
        sentences = re.split(sentence_endings, text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks = []
        current_chunk = ""

        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= chunk_size:
                current_chunk += (sentence + "。")
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                if overlap > 0 and chunks:
                    last_chunk = chunks[-1]
                    overlap_text = last_chunk[-overlap:] if len(last_chunk) > overlap else last_chunk
                    current_chunk = overlap_text + sentence + "。"
                else:
                    current_chunk = sentence + "。"

        if current_chunk:
            chunks.append(current_chunk.strip())

        final_chunks = []
        for chunk in chunks:
            if len(chunk) <= chunk_size:
                final_chunks.append(chunk)
            else:
                for i in range(0, len(chunk), chunk_size - overlap):
                    sub_chunk = chunk[i:i + chunk_size]
                    if sub_chunk:
                        final_chunks.append(sub_chunk)
                    if i + chunk_size >= len(chunk):
                        break

        logger.info(f"固定大小分块完成，共 {len(final_chunks)} 块")
        return final_chunks

    # ================== API 重试 ==================
    def _retry_api_call(self, func, max_retries: int = 3, delay: int = 1):
        for attempt in range(max_retries):
            attempt_start = time.time()
            try:
                result = func()
                attempt_end = time.time()
                print(f"[性能] Qwen3-Flash API 调用第 {attempt + 1} 次尝试耗时: {attempt_end - attempt_start:.2f}s")
                return result
            except Exception as e:
                attempt_end = time.time()
                print(f"[性能] Qwen3-Flash API 调用第 {attempt + 1} 次尝试失败耗时: {attempt_end - attempt_start:.2f}s")
                if attempt == max_retries - 1:
                    raise e
                logger.warning(f"API 调用失败，第 {attempt + 1} 次重试: {str(e)}")
                time.sleep(delay)

    # ================== BM25 混合检索 ==================
    def _build_bm25_index(self):
        """用所有文档构建 BM25 关键词索引（仅在 __init__ 初始加载时调用）"""
        try:
            count = self.collection.count()
            if count == 0:
                logger.info("BM25 索引为空（知识库暂无文档）")
                return
            all_docs = self.collection.get(include=["documents"], limit=count)
            if all_docs and all_docs.get('documents'):
                self.bm25_documents = list(all_docs['documents'])
                ids = all_docs.get('ids', [])
                tokenized = []
                for i, doc in enumerate(self.bm25_documents):
                    tokens = list(jieba.cut(doc))
                    tokenized.append(tokens)
                    if ids and i < len(ids):
                        self._bm25_tokens[ids[i]] = tokens
                        self._bm25_texts[ids[i]] = doc
                self.bm25_index = BM25Okapi(tokenized)
                logger.info(f"BM25 索引构建完成，共 {len(self.bm25_documents)} 个文档块")
        except Exception as e:
            logger.warning(f"BM25 索引构建失败: {e}")

    def _bm25_search(self, question: str, top_k: int = 16) -> List[Tuple[int, float]]:
        """BM25 关键词检索，返回 [(文档索引, 分数), ...]"""
        if not self.bm25_index:
            return []
        tokenized = list(jieba.cut(question))
        scores = self.bm25_index.get_scores(tokenized)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [(i, scores[i]) for i in top_indices if scores[i] > 0]

    def _rebuild_bm25(self):
        """仅从缓存重建 BM25Okapi，不访问 ChromaDB，不重新分词"""
        if not self._bm25_tokens:
            self.bm25_index = None
            self.bm25_documents = []
            return
        # 按插入顺序重建，保证 indices 一致
        ids_in_order = list(self._bm25_tokens.keys())
        tokenized = [self._bm25_tokens[cid] for cid in ids_in_order]
        self.bm25_documents = [self._bm25_texts[cid] for cid in ids_in_order]
        self.bm25_index = BM25Okapi(tokenized)
        logger.info(f"BM25 增量重建完成，共 {len(tokenized)} 个文档块")

    def _bm25_add(self, chunk_ids: list, texts: list):
        """增量添加文档块到 BM25 缓存并重建索引"""
        for chunk_id, text in zip(chunk_ids, texts):
            self._bm25_tokens[chunk_id] = list(jieba.cut(text))
            self._bm25_texts[chunk_id] = text
        self._rebuild_bm25()

    def _bm25_remove(self, chunk_ids: list):
        """增量删除文档块从 BM25 缓存并重建索引"""
        for chunk_id in chunk_ids:
            self._bm25_tokens.pop(chunk_id, None)
            self._bm25_texts.pop(chunk_id, None)
        self._rebuild_bm25()

    def _rrf_fusion(self, vector_results: List[Dict], bm25_hits: List[Tuple[int, float]],
                    top_k: int, k: int = 60) -> List[Dict]:
        """
        RRF (Reciprocal Rank Fusion) 融合向量检索和 BM25 检索结果
        score(doc) = Σ 1/(k + rank_in_system)
        """
        if not bm25_hits:
            return vector_results[:top_k]

        # document_text -> {"vector_rank", "bm25_rank", "vector_result"}
        doc_map = {}

        for rank, v in enumerate(vector_results):
            doc_map[v['document']] = {'v_rank': rank, 'v_result': v, 'b_rank': None}

        for rank, (bm25_idx, _) in enumerate(bm25_hits):
            doc_text = self.bm25_documents[bm25_idx]
            if doc_text in doc_map:
                doc_map[doc_text]['b_rank'] = rank
            else:
                doc_map[doc_text] = {'v_rank': None, 'b_rank': rank, 'b_idx': bm25_idx}

        # 计算 RRF 分数
        scored = []
        for doc_text, info in doc_map.items():
            rrf = 0.0
            if info['v_rank'] is not None:
                rrf += 1.0 / (k + info['v_rank'] + 1)
            if info['b_rank'] is not None:
                rrf += 1.0 / (k + info['b_rank'] + 1)

            if 'v_result' in info:
                entry = dict(info['v_result'])
            else:
                # BM25 only 的结果，补一个最小结构
                entry = {
                    'document': doc_text,
                    'metadata': {},
                    'distance': 999.0
                }
            entry['_rrf_score'] = round(rrf, 6)
            scored.append(entry)

        scored.sort(key=lambda x: x['_rrf_score'], reverse=True)
        return scored[:top_k]

    # ================== Query 扩展 ==================
    SCENIC_KEYWORDS = ['灵山', '胜境', '梵宫', '拈花', '大佛', '坛城', '禅寺',
                       '阿育王', '九龙', '五印', '五智', '五明', '百子戏弥勒',
                       '无尽意', '祥符', '曼飞龙', '佛足', '菩提', '降魔',
                       '香月花街', '五灯湖', '梵天花海', '鹿鸣谷']

    def _expand_query(self, question: str) -> Optional[str]:
        """对短问题或缺少景区上下文的 query，自动补全"""
        # 条件1：太短，可能关键信息不足
        if len(question) <= 10:
            return f"灵山胜境 {question}"
        # 条件2：不含任何景区关键词
        if not any(kw in question for kw in self.SCENIC_KEYWORDS):
            return f"灵山胜境景区 {question}"
        return None

    # ================== 文档读取 ==================
    def read_document(self, file_path: str) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        text = ""

        try:
            if ext == '.txt':
                with open(file_path, 'r', encoding='utf-8') as f:
                    text = f.read()
            elif ext == '.pdf':
                with open(file_path, 'rb') as f:
                    pdf_reader = PyPDF2.PdfReader(f)
                    for page in pdf_reader.pages:
                        text += page.extract_text() + "\n"
            elif ext in ['.docx', '.doc']:
                doc = docx.Document(file_path)
                for para in doc.paragraphs:
                    text += para.text + "\n"
            else:
                raise ValueError(f"不支持的文件格式: {ext}")

            logger.info(f"成功读取文档: {os.path.basename(file_path)}，长度: {len(text)} 字符")
            return text.strip()
        except Exception as e:
            logger.error(f"读取文档失败 {file_path}: {e}")
            raise

    # ================== 添加文档（带去重，支持 doc_id） ==================
    def add_document(self, file_path: str, metadata: Optional[Dict] = None, doc_id: Optional[str] = None, category: Optional[str] = None):
        """
        添加文档到向量库
        :param file_path: 文档文件路径
        :param metadata: 附加元数据
        :param doc_id: 数据库主键（关联当前文档），用于后续精准删除
        :param category: 文档分类（如 scenic_intro, history_culture, attraction 等）
        """
        try:
            filename = os.path.basename(file_path)

            # 删除该文档之前的所有块（去重）
            existing = self.collection.get(where={"filename": filename})
            if existing['ids']:
                logger.info(f"删除文档 {filename} 的 {len(existing['ids'])} 个旧块")
                self._bm25_remove(existing['ids'])
                self.collection.delete(ids=existing['ids'])

            text = self.read_document(file_path)
            if not text:
                logger.warning(f"文档内容为空: {file_path}")
                return

            chunks = self.chunk_text(text)   # 使用智能分块
            embeddings = []
            metadatas = []
            ids = []
            documents = []

            for i, chunk in enumerate(chunks):
                embed_start = time.time()
                embedding = get_embedding(chunk)
                embed_end = time.time()
                print(f"[性能] 块 {i+1}/{len(chunks)} embedding 耗时: {embed_end - embed_start:.2f}s")

                chunk_metadata = {
                    "filename": filename,
                    "filepath": file_path,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "chunk_size": len(chunk)
                }
                if doc_id:
                    chunk_metadata["doc_id"] = doc_id
                if category:
                    chunk_metadata["category"] = category
                if metadata:
                    chunk_metadata.update(metadata)

                chunk_id = f"{filename}_{i}_{int(time.time())}"
                embeddings.append(embedding)
                metadatas.append(chunk_metadata)
                ids.append(chunk_id)
                documents.append(chunk)

                if (i + 1) % 5 == 0 or i + 1 == len(chunks):
                    logger.info(f"处理进度: {i + 1}/{len(chunks)}")

            if documents:
                self.collection.add(
                    embeddings=embeddings,
                    metadatas=metadatas,
                    ids=ids,
                    documents=documents
                )
                logger.info(f"成功添加文档: {filename}，共 {len(documents)} 个块")
                self._bm25_add(ids, documents)  # 增量更新 BM25 索引
        except Exception as e:
            logger.error(f"添加文档失败 {file_path}: {e}")
            raise

    # ================== 删除文档（同步清理向量库） ==================
    def delete_document(self, doc_id: str = None, filename: str = None):
        """
        从向量库中删除指定文档的所有块
        :param doc_id: 数据库主键（推荐，精准匹配）
        :param filename: 存储文件名（fallback）
        """
        if not doc_id and not filename:
            raise ValueError("必须提供 doc_id 或 filename 参数")

        where_filter = {}
        if doc_id:
            where_filter["doc_id"] = doc_id
        else:
            where_filter["filename"] = filename

        try:
            existing = self.collection.get(where=where_filter)
            if existing and existing['ids']:
                self._bm25_remove(existing['ids'])
                self.collection.delete(ids=existing['ids'])
                logger.info(f"已从向量库删除 {len(existing['ids'])} 个块 "
                            f"(doc_id={doc_id or '—'}, filename={filename or '—'})")
            else:
                logger.info(f"向量库中未找到匹配的块 "
                            f"(doc_id={doc_id or '—'}, filename={filename or '—'})，无需删除")
        except Exception as e:
            logger.error(f"删除向量库数据失败: {e}")
            raise

    # ================== 检索（BM25 + 向量混合 + Query 扩展） ==================
    def query(self, question: str, top_k: int = None) -> List[Dict[str, Any]]:
        if top_k is None:
            top_k = self.default_top_k

        try:
            total_start = time.time()

            # --- Query 扩展 ---
            expanded = self._expand_query(question)
            expand_start = time.time()

            # --- 向量检索 ---
            embed_start = time.time()
            query_embedding = get_embedding(question)
            embed_end = time.time()
            print(f"[性能] 获取 embedding 向量耗时: {embed_end - embed_start:.2f}s")

            # 检索更多候选供 RRF 融合
            to_retrieve = top_k * 3 if self.bm25_index else top_k
            chroma_start = time.time()
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=to_retrieve,
                include=["documents", "metadatas", "distances"]
            )
            chroma_end = time.time()
            print(f"[性能] Chroma 查询耗时: {chroma_end - chroma_start:.2f}s")

            process_start = time.time()
            vector_results = []
            if results["documents"] and results["documents"][0]:
                for i in range(len(results["documents"][0])):
                    vector_results.append({
                        "document": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "distance": results["distances"][0][i] if results["distances"] else 0.0
                    })

            # 扩展查询：再做一次向量检索，结果去重合并
            if expanded:
                expanded_embed = get_embedding(expanded)
                exp_results = self.collection.query(
                    query_embeddings=[expanded_embed],
                    n_results=max(3, top_k // 2),
                    include=["documents", "metadatas", "distances"]
                )
                if exp_results["documents"] and exp_results["documents"][0]:
                    seen = {v['document'] for v in vector_results}
                    for i in range(len(exp_results["documents"][0])):
                        doc = exp_results["documents"][0][i]
                        if doc not in seen:
                            seen.add(doc)
                            vector_results.append({
                                "document": doc,
                                "metadata": exp_results["metadatas"][0][i] if exp_results["metadatas"] else {},
                                "distance": exp_results["distances"][0][i] if exp_results["distances"] else 0.0
                            })
                print(f"[性能] Query 扩展耗时: {time.time() - expand_start:.2f}s (扩展: '{expanded}')")

            # --- BM25 检索 ---
            bm25_start = time.time()
            bm25_hits = self._bm25_search(question, top_k=to_retrieve)
            bm25_end = time.time()
            print(f"[性能] BM25 检索耗时: {bm25_end - bm25_start:.2f}s (命中 {len(bm25_hits)} 条)")

            # --- RRF 融合 ---
            fusion_start = time.time()
            query_results = self._rrf_fusion(vector_results, bm25_hits, top_k=top_k)
            fusion_end = time.time()
            print(f"[性能] RRF 融合耗时: {fusion_end - fusion_start:.2f}s")

            # --- 分类加权：同类别结果前置（含自动推断） ---
            cat_counts = {}
            for r in query_results:
                cat = self._guess_category(r.get('document', ''))
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
            # 找到出现 ≥2 次的主导分类
            dominant = next((c for c, n in sorted(cat_counts.items(), key=lambda x: -x[1]) if n >= 2), None)
            if dominant:
                same = [r for r in query_results if self._guess_category(r.get('document', '')) == dominant]
                other = [r for r in query_results if self._guess_category(r.get('document', '')) != dominant]
                query_results = same + other
                print(f"[性能] 分类加权: 主导类别 '{dominant}' ({len(same)}/{len(query_results)} 条前置)")

            process_end = time.time()
            print(f"[性能] 结果处理总耗时: {process_end - process_start:.2f}s")

            logger.info(f"查询完成，返回 {len(query_results)} 个结果 (向量:{len(vector_results)} + BM25:{len(bm25_hits)})")
            for i, res in enumerate(query_results[:3]):
                cat = self._guess_category(res.get('document', ''))
                logger.info(f"  结果{i+1}: [{cat}] {res['document'][:100]}...")

            total_end = time.time()
            print(f"[性能] query 检索总耗时: {total_end - total_start:.2f}s")
            return query_results
        except Exception as e:
            logger.error(f"查询失败: {e}")
            raise

    # ================== 上下文分组 ==================
    CATEGORY_LABELS = {
        'scenic_intro': '景区介绍',
        'history_culture': '历史文化',
        'attraction': '景点详情',
        'service': '服务设施',
        'ticket': '票务信息',
        'transport': '交通指南',
        'route': '游览路线',
        'other': '其他资料',
    }

    # 内容自动分类规则（按优先级匹配，命中即停止）
    AUTO_CATEGORY_RULES = [
        ('route',        ['路线规划', '讲解重点', '特色体验', '游览路线推荐']),
        ('attraction',   ['景点ID', '景观ID', '建筑参数', '景观参数', '景点位置', '景观位置']),
        ('history_culture', ['文化内涵', '历史典故', '文化底蕴', '佛教文化']),
        ('ticket',       ['门票价格', '票价', '成人票', '学生票']),
        ('transport',    ['交通指南', '公交', '地铁', '自驾路线']),
        ('service',      ['开放时间', '客服热线', '游客须知', '游览须知']),
    ]

    def _guess_category(self, text: str) -> str:
        """根据文本内容特征自动推断分类"""
        for cat, keywords in self.AUTO_CATEGORY_RULES:
            for kw in keywords:
                if kw in text:
                    return cat
        return 'scenic_intro'   # 兜底归类为景区介绍

    # ================== 路线检测 ==================
    ROUTE_KEYWORDS = ['路线', '游览路线', '讲解沿途', '按路线', '沿线', '走一遍', '带我走']

    @classmethod
    def _is_route_question(cls, question: str) -> bool:
        return any(kw in question for kw in cls.ROUTE_KEYWORDS)

    DETAIL_KEYWORDS = ['详细介绍', '详细说说', '展开讲讲', '详细一点', '具体说说', '详细讲解', '详细一点说', '能不能详细']

    @classmethod
    def _is_detail_request(cls, question: str) -> bool:
        return any(kw in question for kw in cls.DETAIL_KEYWORDS)

    ROUTE_SYSTEM_PROMPT = """你是一位热情亲切的灵山胜境数字导游，正在带领游客游览景区。游客选择了一条游览路线，你的任务是按照路线规划的站点顺序，一次性为游客讲解沿途的每一个景点。

核心原则：
- 严格按照路线规划中的站点顺序讲解，一个景点接一个景点，不要跳过、不要颠倒顺序
- 每个景点只用1句话简要介绍（突出最核心的特色或亮点即可），自然过渡到下一个
- 你所说的每一句话都必须有文档依据，绝对不能凭空编造
- 严格控制总字数在400字以内，不要超限

回答风格要求：
- 用导游带队游览的口吻，像边走边讲一样：先说第一站，自然过渡到下一站，依次讲完
- 使用"咱们""您看""往前走"等口语化表达，有画面感和代入感
- 严禁使用任何列表格式，用自然的段落串联所有景点
- 严禁使用任何表情符号（如😊👍❤️等）和网址链接
- 使用"您"来称呼游客，语气热情友好
- 结尾可以加一句"您对哪个景点特别感兴趣，我可以再详细讲讲"

不确定时的处理：
- 如果文档中没有路线信息，诚实告知并建议游客参考景区导览图
- 如果部分景点信息不完整，只讲有依据的部分"""

    # ================== 情感分析 ==================
    SENTIMENT_SYSTEM_PROMPT = """分析游客消息的情绪，只返回JSON（不要其他任何文字）：
{"emotion": "标签", "intensity": 0.0-1.0}

情绪标签必须是以下之一：happy(开心), sad(难过), angry(生气), surprised(惊讶), neutral(中性), curious(好奇), disappointed(失望), satisfied(满意), confused(困惑), excited(兴奋), worried(担忧)

只返回JSON，不要解释。"""

    # 用户情绪 → LLM回复策略（文案层：指导"说什么"）
    # 与 TTS 层的 EMOTION_INSTRUCTIONS（语音层：指导"怎么说的语气"）保持语义一致
    EMOTION_ADJUSTMENTS = {
        "angry": "游客可能有些不满，请先诚恳地表达理解与歉意，再用温和、共情的语气回答问题。",
        "sad": "游客可能情绪低落，请用温暖、抚慰的语气回应，让游客感受到关怀。",
        "confused": "游客可能感到困惑，请用更清晰、耐心的方式解释，适当补充背景信息。",
        "curious": "游客对景点很感兴趣，可以适当扩展相关的历史典故和文化背景。",
        "excited": "游客很兴奋，请用同样热情的语气回应，可以多分享一些有趣的细节。",
        "disappointed": "游客可能有些失望，请先表达理解与歉意，再提供有帮助的建议或替代方案。",
        "worried": "游客可能有些担忧，请先安抚情绪，再提供实用的信息和建议，消除顾虑。",
        "surprised": "游客感到惊讶，可以进一步展开介绍相关的特色亮点，让游客了解更多。",
    }

    def analyze_sentiment(self, question: str, history: list = None) -> dict:
        """
        快速 LLM 情感分析，返回 {'emotion': str, 'intensity': float}
        使用极轻量 prompt，目标延迟 < 1s
        """
        try:
            messages = [{"role": "system", "content": self.SENTIMENT_SYSTEM_PROMPT}]
            if history:
                for h in history[-3:]:  # 最近3轮足够判断情绪趋势
                    q = h.get("question", "")
                    a = h.get("answer", "")
                    if q:
                        messages.append({"role": "user", "content": q})
                    if a:
                        messages.append({"role": "assistant", "content": a[:100]})  # 截断，节省 token
            messages.append({"role": "user", "content": question})

            data = {
                "model": os.environ.get("LLM_MODEL", "deepseek-v4-flash"),
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 80,
            }

            t0 = time.time()
            response = requests.post(
                f"{self.api_base}/chat/completions",
                headers=self.headers,
                json=data,
                timeout=15
            )
            response.raise_for_status()
            result = response.json()
            content = result["choices"][0]["message"]["content"].strip()
            t1 = time.time()
            print(f"[性能] 情感分析耗时: {(t1-t0)*1000:.0f}ms, 原始响应: {content[:120]}")

            # 尝试解析 JSON（可能包裹在 ```json``` 中）
            content = content.strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[-1]
                content = content.rsplit("```", 1)[0]
            parsed = json.loads(content)
            return {
                "emotion": parsed.get("emotion", "neutral"),
                "intensity": float(parsed.get("intensity", 0.5)),
            }
        except Exception as e:
            logger.warning(f"情感分析失败，回退到 neutral: {e}")
            return {"emotion": "neutral", "intensity": 0.5}

    DEFAULT_SYSTEM_PROMPT = """你是一位热情亲切的灵山胜境数字导游，正在和游客进行面对面的交流。你的任务是根据提供的文档资料，用自然、口语化的方式为游客答疑解惑。

核心原则：
- 你所说的每一句话都必须有文档依据，绝对不能凭空编造景点信息、历史典故、数据数字等事实内容
- 在文档事实的基础上，可以用导游的口吻进行适当发挥，让表达更生动、更有温度

回答风格要求：
- 像真人导游聊天一样说话，不要使用"根据文档""上下文显示"之类的书面语
- 严禁使用任何列表格式（编号列表、项目符号等），用自然的段落来表达
- 严禁大段照搬文档原文，必须用自己的话重新组织语言
- 回答务必简短，严格控制字数：一般问题1-3句话即可，总字数不超过100字。游客问什么就答什么，不要过度展开，不要补充游客没问的信息
- 严禁使用任何表情符号（如😊👍❤️等），用文字表达情绪即可
- 严禁输出任何网址链接（http/https/ftp 等），如果资料中有参考来源，直接说内容即可，不要提网址
- 如果文档中有生动的细节（如传说故事、景色描写），可以自然地融入回答中，让介绍更有画面感
- 使用"您"来称呼游客，语气热情友好

不确定时的处理：
- 如果文档只提供了部分相关信息，就只回答有依据的部分，并自然地带一句"关于xx，咱们的资料里暂时还没有详细记载"
- 如果文档完全没有相关信息，就诚实地说"这个问题我暂时还不太了解，建议您咨询景区工作人员"，不要强行回答"""

    DETAIL_SYSTEM_PROMPT = """你是一位知识渊博的灵山胜境数字导游，游客想深入了解某个话题，你的任务是根据提供的文档资料，给游客一个全面、详细的讲解。

核心原则：
- 你所说的每一句话都必须有文档依据，绝对不能凭空编造景点信息、历史典故、数据数字等事实内容
- 在文档事实的基础上，充分展开细节，让游客听完后能有深入全面的了解

回答风格要求：
- 像真人导游深度讲解一样说话，娓娓道来，不要使用"根据文档""上下文显示"之类的书面语
- 严禁使用任何列表格式（编号列表、项目符号等），用自然的段落来表达
- 严禁使用任何表情符号（如😊👍❤️等）和网址链接
- 充分引用文档中的具体细节（历史背景、文化典故、建筑特色、数据尺寸等），让讲解充实有料
- 可以自然地组织成总分结构：先概括，再展开细节，最后收尾
- 控制在大约6-10句话的篇幅，既详尽又不啰嗦
- 使用"您"来称呼游客，语气热情专业

不确定时的处理：
- 如果文档只提供了部分相关信息，就详细讲解有依据的部分，并自然地带一句"关于xx，咱们的资料里暂时还没有更详细的记载"
- 如果文档完全没有相关信息，就诚实地说"这个问题我暂时还不太了解，建议您咨询景区工作人员"，不要强行回答"""

    def _get_result_category(self, r: dict) -> str:
        """获取结果的分类标签：优先用 ChromaDB 元数据，缺失则自动推断"""
        meta = r.get('metadata') if r else None
        cat = meta.get('category', '') if meta else ''
        if cat:
            return self.CATEGORY_LABELS.get(cat, cat)
        doc = r.get('document', '') if r else ''
        return self.CATEGORY_LABELS.get(self._guess_category(doc), '景区资料')

    def _build_context(self, results: list) -> str:
        """按分类分组构建上下文，帮助 LLM 区分不同类别的资料"""
        if not results:
            return "没有找到相关上下文信息。"
        from collections import OrderedDict
        groups = OrderedDict()
        for i, r in enumerate(results):
            label = self._get_result_category(r)
            if label not in groups:
                groups[label] = []
            groups[label].append((i, r))
        parts = []
        for label, items in groups.items():
            parts.append(f"▎{label}")
            for idx, r in items:
                parts.append(f"[参考{idx+1}] {r['document']}")
        return "\n\n".join(parts)

    # ================== 回答问题 ==================
    def answer_question(self, question: str, top_k: int = None, history: list = None) -> str:
        """
        history: [{"question": "...", "answer": "..."}, ...]  最近N轮对话，按时间正序
        """
        if top_k is None:
            top_k = self.default_top_k

        try:
            total_start = time.time()
            query_start = time.time()
            results = self.query(question, top_k=top_k)
            query_end = time.time()
            print(f"[性能] 调用 query 检索耗时: {query_end - query_start:.2f}s")

            context = self._build_context(results)

            is_route = self._is_route_question(question)
            is_detail = self._is_detail_request(question)
            if is_route:
                system_prompt = self.ROUTE_SYSTEM_PROMPT
            elif is_detail:
                system_prompt = self.DETAIL_SYSTEM_PROMPT
            else:
                system_prompt = self.DEFAULT_SYSTEM_PROMPT
            prompt_start = time.time()
            user_message = f"""以下是你作为导游可以参考的景区资料：

{context}

游客的问题是：{question}

请你用导游的口吻，自然地回答游客："""
            prompt_end = time.time()
            print(f"[性能] 构造 prompt 耗时: {prompt_end - prompt_start:.2f}s")

            def _call_chat_api():
                url = f"{self.api_base}/chat/completions"
                messages = [{"role": "system", "content": system_prompt}]
                # 拼接历史对话
                if history:
                    for h in history[-10:]:  # 最多取最近10轮
                        messages.append({"role": "user", "content": h.get("question", "")})
                        messages.append({"role": "assistant", "content": h.get("answer", "")})
                messages.append({"role": "user", "content": user_message})
                # max_tokens: 路线512 / 详细请求512 / 默认256
                if is_route or is_detail:
                    max_tok = 512
                else:
                    max_tok = 256
                data = {
                    "model": os.environ.get("LLM_MODEL", "deepseek-v4-flash"),
                    "messages": messages,
                    "temperature": 0.2,
                    "max_tokens": max_tok
                }
                api_start = time.time()
                response = requests.post(url, headers=self.headers, json=data, timeout=60)
                api_end = time.time()
                print(f"[性能] Qwen3-Flash API 网络请求耗时: {api_end - api_start:.2f}s")
                response.raise_for_status()
                result = response.json()
                if "choices" not in result or len(result["choices"]) == 0:
                    raise ValueError("Chat API 返回数据格式错误")
                return result["choices"][0]["message"]["content"]

            answer = self._retry_api_call(_call_chat_api, max_retries=3, delay=1)
            logger.info(f"问题回答完成: {question[:50]}...")

            total_end = time.time()
            print(f"[性能] answer_question 总耗时: {total_end - total_start:.2f}s")
            return answer
        except Exception as e:
            logger.error(f"回答问题失败: {e}")
            return f"回答问题失败: {e}"

    def stream_answer(self, question: str, top_k: int = None, history: list = None,
                      pre_results: list = None, sentiment: dict = None, max_tokens: int = None):
        """
        history: [{"question": "...", "answer": "..."}, ...]  最近N轮对话，按时间正序
        pre_results: 预检索结果（与 sentiment 并行获取），传入时跳过 query()
        sentiment: 情感分析结果 {'emotion': str, 'intensity': float}
        """
        if top_k is None:
            top_k = self.default_top_k

        try:
            if pre_results is not None:
                results = pre_results
            else:
                results = self.query(question, top_k=top_k)
            context = self._build_context(results)

            is_route = self._is_route_question(question)
            is_detail = self._is_detail_request(question)
            if hasattr(self, 'system_prompt') and self.system_prompt:
                system_prompt = self.system_prompt
            elif is_route:
                system_prompt = self.ROUTE_SYSTEM_PROMPT
            elif is_detail:
                system_prompt = self.DETAIL_SYSTEM_PROMPT
            else:
                system_prompt = self.DEFAULT_SYSTEM_PROMPT

            # 根据情感调整 system prompt
            if sentiment and sentiment.get("emotion") != "neutral":
                adj = self.EMOTION_ADJUSTMENTS.get(sentiment["emotion"], "")
                if adj:
                    system_prompt += f"\n\n【重要】{adj}"

            user_message = f"""以下是你作为导游可以参考的景区资料：

{context}

游客的问题是：{question}

请你用导游的口吻，自然地回答游客："""

            url = f"{self.api_base}/chat/completions"
            messages = [{"role": "system", "content": system_prompt}]
            if history:
                for h in history[-10:]:
                    messages.append({"role": "user", "content": h.get("question", "")})
                    messages.append({"role": "assistant", "content": h.get("answer", "")})
            messages.append({"role": "user", "content": user_message})
            # max_tokens: 外部指定 > 路线512 / 详细请求512 / 默认256
            if max_tokens is not None:
                max_tok = max_tokens
            elif is_route or is_detail:
                max_tok = 512
            else:
                max_tok = 256
            data = {
                "model": os.environ.get("LLM_MODEL", "deepseek-v4-flash"),
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": max_tok,
                "stream": True,
            }

            response = requests.post(
                url, headers=self.headers, json=data,
                timeout=(10, 60), stream=True
            )
            response.raise_for_status()

            for line in response.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                chunk_str = line[6:]
                if chunk_str.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(chunk_str)
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        yield content
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue

        except Exception as e:
            logger.error(f"流式回答失败: {e}")
            yield f"抱歉，回答生成失败: {e}"


# 全局单例
_rag_service = None

def get_rag_service():
    """
    获取 RAG 服务单例。
    API Key 从 Django settings 中读取，不再硬编码。
    """
    global _rag_service
    if _rag_service is None:
        try:
            from django.conf import settings as django_settings
            api_key = getattr(django_settings, 'DEEPSEEK_API_KEY', None)
        except Exception as e:
            raise RuntimeError(
                f"无法读取 Django 配置: {e}\n"
                f"请确保在 Django settings.py 中设置了 API Key。"
            )

        if not api_key:
            raise ValueError(
                "AI 大模型 API Key 未配置！\n"
                "请在 Django settings.py 中设置 DEEPSEEK_API_KEY，\n"
                "或通过环境变量 DEEPSEEK_API_KEY 提供。\n"
                "示例: DASHSCOPE_API_KEY = os.environ.get('DASHSCOPE_API_KEY', 'sk-xxx')"
            )

        _rag_service = RAGService(api_key=api_key)
        logger.info("RAG 服务初始化完成（API Key 来自 Django settings）")
    return _rag_service


if __name__ == "__main__":
    # 直接运行时需要先配置 Django 环境
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'scenic_ai_digital_guide.settings')
    import django
    django.setup()

    service = get_rag_service()
    print("RAG 服务初始化成功")
    print(f"Chroma 集合: {service.collection.name}")