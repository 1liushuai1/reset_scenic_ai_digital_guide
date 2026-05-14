#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 Chroma 向量库中的所有文本块导出到 Word 文档
"""

import chromadb
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
import os

# 配置
CHROMA_PATH = "./chroma_data"  # Chroma 数据目录
COLLECTION_NAME = "scenic_knowledge"  # 集合名称
OUTPUT_FILE = "chroma_export.docx"  # 输出 Word 文件名


def main():
    # 连接 Chroma
    print(f"正在连接 Chroma 数据库: {CHROMA_PATH}")
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_collection(COLLECTION_NAME)

    total = collection.count()
    print(f"集合 '{COLLECTION_NAME}' 中共有 {total} 个文本块")

    if total == 0:
        print("没有数据，退出。")
        return

    # 获取所有数据（不分批，数据量不大时直接获取）
    # 如果数据量很大（>1000），建议分页获取，这里简单处理
    results = collection.get()

    documents = results.get('documents', [])
    metadatas = results.get('metadatas', [])
    ids = results.get('ids', [])

    # 创建 Word 文档
    doc = Document()

    # 添加标题
    title = doc.add_heading(f'Chroma 数据导出 - {COLLECTION_NAME}', level=1)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

    # 添加统计信息
    doc.add_paragraph(f"导出时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    doc.add_paragraph(f"总块数: {total}")
    doc.add_paragraph()

    # 遍历每个块
    for idx, (doc_id, metadata, content) in enumerate(zip(ids, metadatas, documents), start=1):
        # 添加标题（块编号和 ID）
        heading = doc.add_heading(f"块 {idx} (ID: {doc_id})", level=2)

        # 添加元数据
        p = doc.add_paragraph()
        p.add_run("来源文件: ").bold = True
        p.add_run(metadata.get('filename', '未知'))
        p.add_run("\n")
        p.add_run("块索引: ").bold = True
        p.add_run(str(metadata.get('chunk_index', '未知')))
        p.add_run("\n")
        if metadata.get('filepath'):
            p.add_run("文件路径: ").bold = True
            p.add_run(metadata.get('filepath', ''))
            p.add_run("\n")

        # 添加文本内容（使用等宽字体）
        content_para = doc.add_paragraph()
        content_para.add_run("文本内容:").bold = True
        content_para = doc.add_paragraph(content)
        content_para.style.font.name = 'Consolas'
        content_para.style.font.size = Pt(10)

        # 添加分隔线
        doc.add_paragraph("_" * 60)

    # 保存文档
    doc.save(OUTPUT_FILE)
    print(f"\n✅ 导出完成！文件保存为: {OUTPUT_FILE}")
    print(f"文件路径: {os.path.abspath(OUTPUT_FILE)}")


if __name__ == "__main__":
    main()