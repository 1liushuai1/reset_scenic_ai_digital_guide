#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 RAG 服务
"""

import os
import sys
import time
from pathlib import Path

# 设置 HuggingFace 缓存目录（必须在导入 rag_service 之前）
os.environ['HF_HOME'] = str(Path(__file__).parent / 'huggingface')
os.environ['HF_HUB_OFFLINE'] = '1'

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

def test_rag_service():
    """测试 RAG 服务"""
    print("=" * 60)
    print("RAG 服务测试开始")
    print("=" * 60)

    # 初始化 RAG 服务
    try:
        api_key = "sk-5dc69388793449f2a50f29b9b8917d9d"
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
    print("RAG 服务测试完成")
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
    print("RAG 服务测试脚本")
    print("注意：运行前请确保已安装所需依赖包")
    print()

    # 检查依赖
    if not check_dependencies():
        print("\n依赖检查失败，请先安装缺失的包")
        return

    # 运行测试
    try:
        success = test_rag_service()
        if success:
            print("\n测试成功完成！")
        else:
            print("\n测试失败！")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n测试过程中发生未预期错误: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()