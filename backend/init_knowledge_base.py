#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
初始化知识库 — 将 docinfo/ 下的文档分块向量化存入 ChromaDB
"""

import os
import sys
import time
from pathlib import Path

# 加载项目根目录的 .env 文件
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key not in os.environ:
                os.environ[key] = value.strip()

# 设置 HuggingFace 缓存目录（必须在导入 rag_service 之前）
_hf_home = os.environ.setdefault('HF_HOME', str(Path(__file__).resolve().parent / 'huggingface'))
# 将相对路径转为绝对路径（.env 中 ./huggingface 需相对于 backend/ 解析）
if not os.path.isabs(_hf_home):
    _hf_home = os.path.abspath(os.path.join(Path(__file__).resolve().parent, _hf_home))
os.environ['HF_HOME'] = _hf_home

# 离线模式由 .env 控制，此处不再硬编码
# 在导入模型前检查缓存是否存在
def _check_embedding_cache():
    """检查向量模型是否已下载；未缓存且处于离线模式时给出明确指引"""
    hf_home = os.environ['HF_HOME']
    model_dir = os.path.join(hf_home, "hub", "models--BAAI--bge-small-zh")
    if os.path.isdir(model_dir):
        return True  # 已缓存

    offline = os.environ.get("HF_HUB_OFFLINE", "").strip() == "1"
    if offline:
        print()
        print("!" * 60)
        print("!!  向量模型未下载，且当前处于离线模式 (HF_HUB_OFFLINE=1)")
        print("!!")
        print("!!  解决方法（任选其一）：")
        print("!!")
        print("!!  方案一 — 用虚拟环境 Python 预下载：")
        print("!!    backend\\backend_venv\\Scripts\\python.exe download_models.py --embedding")
        print("!!")
        print("!!  方案二 — 临时允许在线下载（将 .env 中 HF_HUB_OFFLINE 改为 0）：")
        print("!!    HF_HUB_OFFLINE=0")
        print("!!    然后重新运行本脚本，模型会在首次使用时自动下载 (~185MB)")
        print("!" * 60)
        print()
        return False
    else:
        # 非离线模式，允许在线下载
        print("向量模型未缓存，将在首次使用时自动下载 (~185MB)...")
        return True

if not _check_embedding_cache():
    sys.exit(1)

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rag_service import RAGService

def test_document_ingestion(service: RAGService):
    """测试文档导入"""
    print("=" * 60)
    print("开始测试文档导入")
    print("=" * 60)

    # 文档路径
    doc_dir = "./docinfo"
    documents = [
        "灵山胜境_知识库检索.txt"
    ]

    if not os.path.exists(doc_dir):
        print(f"错误：文档目录不存在: {doc_dir}")
        print("请确保 docinfo 文件夹存在，并包含以下文档：")
        for doc in documents:
            print(f"  - {doc}")
        return False

    for doc_name in documents:
        doc_path = os.path.join(doc_dir, doc_name)
        if not os.path.exists(doc_path):
            print(f"警告：文档不存在: {doc_path}")
            continue

        try:
            print(f"\n正在处理文档: {doc_name}")
            start_time = time.time()
            service.add_document(doc_path)
            elapsed = time.time() - start_time
            print(f"文档处理完成，耗时: {elapsed:.2f} 秒")
        except Exception as e:
            print(f"处理文档失败 {doc_name}: {str(e)}")
            return False

    print(f"\n文档导入完成，知识库中共有 {service.collection.count()} 个文本块")
    return True

def test_queries(service: RAGService):
    """测试查询"""
    print("\n" + "=" * 60)
    print("开始测试查询")
    print("=" * 60)

    test_questions = [
        "灵山大佛有多高？"
    ]

    for i, question in enumerate(test_questions, 1):
        print(f"\n问题 {i}: {question}")
        print("-" * 40)

        try:
            # 1. 先检索相关上下文
            print("检索到的参考上下文：")
            results = service.query(question, top_k=5)

            if not results:
                print("  未找到相关上下文")
            else:
                # 打印前2个参考块
                for j, result in enumerate(results[:2], 1):
                    doc_text = result["document"]
                    # 只显示前100个字符
                    preview = doc_text[:100] + "..." if len(doc_text) > 100 else doc_text
                    filename = result["metadata"].get("filename", "未知文件")
                    print(f"  参考{j} (来自: {filename}):")
                    print(f"    {preview}")
                    print()

            # 2. 回答问题
            print("生成答案：")
            start_time = time.time()
            answer = service.answer_question(question)
            elapsed = time.time() - start_time
            print(f"  回答 (生成耗时: {elapsed:.2f}秒):")
            print(f"  {answer}")
            print()

        except Exception as e:
            print(f"  查询失败: {str(e)}")

def init_knowledge_base():
    """初始化知识库"""
    print("=" * 60)
    print("知识库初始化开始")
    print("=" * 60)

    # 初始化 RAG 服务
    try:
        api_key = os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("DASHSCOPE_API_KEY", "")
        if not api_key:
            print("错误：未设置 DASHSCOPE_API_KEY，请在项目根目录 .env 文件中配置")
            return False
        service = RAGService(api_key=api_key)
        print("RAG 服务初始化成功")
        print(f"Chroma 集合: {service.collection.name}")
        print(f"当前集合中文档数量: {service.collection.count()}")
    except Exception as e:
        print(f"RAG 服务初始化失败: {str(e)}")
        return False

    # 测试文档导入
    if not test_document_ingestion(service):
        print("文档导入测试失败，跳过查询测试")
        return False

    # 测试查询
    test_queries(service)

    print("=" * 60)
    print("知识库初始化完成")
    print("=" * 60)
    return True

def check_dependencies():
    """检查依赖"""
    print("检查依赖包...")
    dependencies = {
        "requests": "requests",
        "chromadb": "chromadb",
        "PyPDF2": "PyPDF2",
        "python-docx": "docx",
        "sentence-transformers": "sentence_transformers"
    }

    missing = []
    for pkg_name, import_name in dependencies.items():
        try:
            __import__(import_name)
            print(f"  [OK] {pkg_name}")
        except ImportError:
            print(f"  [FAIL] {pkg_name} 未安装")
            missing.append(pkg_name)

    if missing:
        print(f"\n缺少依赖包，请安装: pip install {' '.join(missing)}")
        return False

    print("所有依赖包检查通过")
    return True

def main():
    """主函数"""
    print("知识库初始化脚本")
    print("运行前请确保已安装所需依赖包")
    print()

    # 检查依赖
    if not check_dependencies():
        print("\n依赖检查失败，请先安装缺失的包")
        return

    # 初始化知识库
    try:
        success = init_knowledge_base()
        if success:
            print("\n初始化成功！")
        else:
            print("\n初始化失败！")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n初始化被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n初始化过程中发生未预期错误: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()