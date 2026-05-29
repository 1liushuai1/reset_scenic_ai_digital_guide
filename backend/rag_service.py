#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 服务实现，基于本地 embedding 模型和 DeepSeek Chat API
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
        self.api_base = "https://api.deepseek.com/v1"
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
            cleaned = [block.strip() for block in blocks if block.strip()]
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
                print(f"[性能] DeepSeek API 调用第 {attempt + 1} 次尝试耗时: {attempt_end - attempt_start:.2f}s")
                return result
            except Exception as e:
                attempt_end = time.time()
                print(f"[性能] DeepSeek API 调用第 {attempt + 1} 次尝试失败耗时: {attempt_end - attempt_start:.2f}s")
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
    def add_document(self, file_path: str, metadata: Optional[Dict] = None, doc_id: Optional[str] = None):
        """
        添加文档到向量库
        :param file_path: 文档文件路径
        :param metadata: 附加元数据
        :param doc_id: 数据库主键（关联当前文档），用于后续精准删除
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

            process_end = time.time()
            print(f"[性能] 结果处理总耗时: {process_end - process_start:.2f}s")

            logger.info(f"查询完成，返回 {len(query_results)} 个结果 (向量:{len(vector_results)} + BM25:{len(bm25_hits)})")
            for i, res in enumerate(query_results[:3]):
                logger.info(f"  结果{i+1}: {res['document'][:100]}...")

            total_end = time.time()
            print(f"[性能] query 检索总耗时: {total_end - total_start:.2f}s")
            return query_results
        except Exception as e:
            logger.error(f"查询失败: {e}")
            raise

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

            if not results:
                context = "没有找到相关上下文信息。"
            else:
                context_parts = [f"[参考{i+1}] {r['document']}" for i, r in enumerate(results)]
                context = "\n\n".join(context_parts)

            prompt_start = time.time()
            system_prompt = """你是一位热情亲切的灵山胜境数字导游，正在和游客进行面对面的交流。你的任务是根据提供的文档资料，用自然、口语化的方式为游客答疑解惑。

核心原则：
- 你所说的每一句话都必须有文档依据，绝对不能凭空编造景点信息、历史典故、数据数字等事实内容
- 在文档事实的基础上，可以用导游的口吻进行适当发挥，让表达更生动、更有温度

回答风格要求：
- 像真人导游聊天一样说话，不要使用"根据文档""上下文显示"之类的书面语
- 严禁使用任何列表格式（编号列表、项目符号等），用自然的段落来表达
- 严禁大段照搬文档原文，必须用自己的话重新组织语言
- 回答简洁明了，一般控制在2-4句话以内，游客问什么就答什么，不要过度展开
- 如果文档中有生动的细节（如传说故事、景色描写），可以自然地融入回答中，让介绍更有画面感
- 使用"您"来称呼游客，语气热情友好

不确定时的处理：
- 如果文档只提供了部分相关信息，就只回答有依据的部分，并自然地带一句"关于xx，咱们的资料里暂时还没有详细记载"
- 如果文档完全没有相关信息，就诚实地说"这个问题我暂时还不太了解，建议您咨询景区工作人员"，不要强行回答"""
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
                data = {
                    "model": "deepseek-chat",
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 512
                }
                api_start = time.time()
                response = requests.post(url, headers=self.headers, json=data, timeout=60)
                api_end = time.time()
                print(f"[性能] DeepSeek API 网络请求耗时: {api_end - api_start:.2f}s")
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

    def stream_answer(self, question: str, top_k: int = None, history: list = None):
        """
        history: [{"question": "...", "answer": "..."}, ...]  最近N轮对话，按时间正序
        """
        """
        流式回答：逐 token yield DeepSeek 生成的内容。
        用于 SSE 流式推送给前端 + 句级 TTS 流水线。
        """
        if top_k is None:
            top_k = self.default_top_k

        try:
            results = self.query(question, top_k=top_k)
            if not results:
                context = "没有找到相关上下文信息。"
            else:
                context_parts = [f"[参考{i+1}] {r['document']}" for i, r in enumerate(results)]
                context = "\n\n".join(context_parts)

            system_prompt = self.system_prompt if hasattr(self, 'system_prompt') and self.system_prompt else """你是一位热情亲切的灵山胜境数字导游，正在和游客进行面对面的交流。你的任务是根据提供的文档资料，用自然、口语化的方式为游客答疑解惑。

核心原则：
- 你所说的每一句话都必须有文档依据，绝对不能凭空编造景点信息、历史典故、数据数字等事实内容
- 在文档事实的基础上，可以用导游的口吻进行适当发挥，让表达更生动、更有温度

回答风格要求：
- 像真人导游聊天一样说话，不要使用"根据文档""上下文显示"之类的书面语
- 严禁使用任何列表格式（编号列表、项目符号等），用自然的段落来表达
- 严禁大段照搬文档原文，必须用自己的话重新组织语言
- 回答简洁明了，一般控制在2-4句话以内，游客问什么就答什么，不要过度展开
- 如果文档中有生动的细节（如传说故事、景色描写），可以自然地融入回答中，让介绍更有画面感
- 使用"您"来称呼游客，语气热情友好

不确定时的处理：
- 如果文档只提供了部分相关信息，就只回答有依据的部分，并自然地带一句"关于xx，咱们的资料里暂时还没有详细记载"
- 如果文档完全没有相关信息，就诚实地说"这个问题我暂时还不太了解，建议您咨询景区工作人员"，不要强行回答"""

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
            data = {
                "model": "deepseek-chat",
                "messages": messages,
                "temperature": 0.4,
                "max_tokens": 512,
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
                f"请确保在 Django settings.py 中设置了 DEEPSEEK_API_KEY。"
            )

        if not api_key:
            raise ValueError(
                "DeepSeek API Key 未配置！\n"
                "请在 Django settings.py 中设置 DEEPSEEK_API_KEY，\n"
                "或通过环境变量 DEEPSEEK_API_KEY 提供。\n"
                "示例: DEEPSEEK_API_KEY = os.environ.get('DEEPSEEK_API_KEY', 'sk-xxx')"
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