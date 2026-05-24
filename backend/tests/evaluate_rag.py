#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG 检索精度评估脚本
用法: python tests/evaluate_rag.py [--top-k 8] [--output results.json]
"""

import json
import os
import sys
import time
import math
import argparse
from pathlib import Path
from collections import defaultdict

# Windows 终端 GBK 编码兼容
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# 添加 backend 目录到路径
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'scenic_ai_digital_guide.settings')
os.environ['HF_HOME'] = str(BACKEND_DIR / 'huggingface')
os.environ['HF_HUB_OFFLINE'] = '1'

import django
django.setup()

from rag_service import get_rag_service


def load_test_set(path: str) -> list:
    """加载测试集"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def is_relevant(chunk_text: str, expected_sections: list) -> bool:
    """判断检索块是否与预期章节相关"""
    for section in expected_sections:
        if f'【{section}】' in chunk_text:
            return True
    return False


def compute_ndcg(relevances: list, k: int) -> float:
    """计算 NDCG@k"""
    dcg = 0.0
    for i, rel in enumerate(relevances[:k]):
        dcg += rel / math.log2(i + 2)  # i+2 because log2(1) = 0

    ideal_relevances = sorted(relevances, reverse=True)
    idcg = 0.0
    for i, rel in enumerate(ideal_relevances[:k]):
        idcg += rel / math.log2(i + 2)

    return dcg / idcg if idcg > 0 else 0.0


def evaluate(test_set_path: str, top_k: int = 8) -> dict:
    """运行评估"""
    print('=' * 65)
    print(f'  RAG 检索精度评估')
    print(f'  测试集: {test_set_path}')
    print(f'  检索数量 top_k: {top_k}')
    print(f'  评估指标: Hit@1, Hit@3, Hit@5, MRR, NDCG')
    print('=' * 65)

    # 初始化 RAG 服务
    print('\n[1/3] 初始化 RAG 服务...')
    start = time.time()
    service = get_rag_service()
    print(f'  ChromaDB 集合: {service.collection.name}')
    print(f'  文档块总数: {service.collection.count()}')
    print(f'  初始化耗时: {time.time() - start:.1f}s')

    # 加载测试集
    print(f'\n[2/3] 加载测试集...')
    test_cases = load_test_set(test_set_path)
    print(f'  测试用例数量: {len(test_cases)}')

    # 按难度统计
    difficulty_count = defaultdict(int)
    type_count = defaultdict(int)
    for case in test_cases:
        difficulty_count[case.get('difficulty', 'unknown')] += 1
        type_count[case.get('type', 'unknown')] += 1
    print(f'  难度分布: {dict(difficulty_count)}')
    print(f'  类型分布: {dict(type_count)}')

    # 运行评估
    print(f'\n[3/3] 逐题评估中...')
    print('-' * 65)

    results = []
    hit_ranks = {1: 0, 3: 0, 5: 0, 8: 0}
    mrr_sum = 0.0
    ndcg_scores = []
    total_time = 0.0

    for idx, case in enumerate(test_cases):
        qid = case['id']
        question = case['question']
        expected = case['expected_sections']
        difficulty = case.get('difficulty', 'unknown')
        qtype = case.get('type', 'unknown')

        # 检索
        q_start = time.time()
        retrieved = service.query(question, top_k=top_k)
        q_time = time.time() - q_start
        total_time += q_time

        # 计算相关性
        relevance_list = []
        hit_details = []
        first_hit_rank = None

        for i, r in enumerate(retrieved):
            rank = i + 1
            relevant = is_relevant(r['document'], expected)
            relevance_list.append(1 if relevant else 0)

            if relevant and first_hit_rank is None:
                first_hit_rank = rank

            hit_details.append({
                'rank': rank,
                'relevant': relevant,
                'distance': round(r.get('distance', 0), 4),
                'preview': r['document'][:100].replace('\n', ' ')
            })

        # 统计 Hit@k
        for k in hit_ranks.keys():
            if any(relevance_list[:k]):
                hit_ranks[k] += 1

        # MRR
        if first_hit_rank:
            mrr_sum += 1.0 / first_hit_rank

        # NDCG
        ndcg = compute_ndcg(relevance_list, min(5, len(relevance_list)))
        ndcg_scores.append(ndcg)

        # 输出每道题的结果
        status = 'PASS' if first_hit_rank else 'FAIL'
        symbol = 'PASS' if first_hit_rank else 'FAIL'
        print(f'  [{symbol}] #{qid:02d} | {difficulty:6s} | {qtype:9s} | '
              f'Hit: {str(first_hit_rank or "-"):>3} | '
              f'{question[:45]}...')

        if not first_hit_rank:
            # 显示实际检索到的前3个块
            print(f'      预期章节: {expected}')
            print(f'      实际检索前3:')
            for j, r in enumerate(retrieved[:3]):
                preview = r['document'][:80].replace('\n', ' ')
                print(f'        #{j+1} [dist={r["distance"]:.4f}] {preview}...')

        results.append({
            'id': qid,
            'question': question,
            'expected_sections': expected,
            'difficulty': difficulty,
            'type': qtype,
            'first_hit_rank': first_hit_rank,
            'passed': first_hit_rank is not None,
            'retrieval_time_ms': int(q_time * 1000),
            'hit_details': hit_details
        })

    # 汇总
    n = len(test_cases)
    print('\n' + '=' * 65)
    print('  评估结果汇总')
    print('=' * 65)

    print(f'\n  ▸ 样本数: {n}')
    print(f'  ▸ 平均检索耗时: {total_time / n * 1000:.0f}ms')

    print(f'\n  ▸ Hit@1:  {hit_ranks[1]:>3}/{n}  ({hit_ranks[1]/n*100:5.1f}%)')
    print(f'  ▸ Hit@3:  {hit_ranks[3]:>3}/{n}  ({hit_ranks[3]/n*100:5.1f}%)')
    print(f'  ▸ Hit@5:  {hit_ranks[5]:>3}/{n}  ({hit_ranks[5]/n*100:5.1f}%)')
    print(f'  ▸ Hit@8:  {hit_ranks[8]:>3}/{n}  ({hit_ranks[8]/n*100:5.1f}%)')

    mrr = mrr_sum / n
    avg_ndcg = sum(ndcg_scores) / n
    print(f'\n  ▸ MRR:     {mrr:.4f}')
    print(f'  ▸ NDCG@5:  {avg_ndcg:.4f}')

    # 按难度分析
    print(f'\n  ── 按难度分组 ──')
    for diff in ['easy', 'medium', 'hard']:
        diff_cases = [r for r in results if r['difficulty'] == diff]
        if not diff_cases:
            continue
        passed = sum(1 for r in diff_cases if r['passed'])
        print(f'  {diff:8s}: {passed}/{len(diff_cases)} 通过 ({passed/len(diff_cases)*100:.0f}%)')

    # 按类型分析
    print(f'\n  ── 按题型分组 ──')
    for qtype in ['factoid', 'cultural', 'practical', 'route']:
        type_cases = [r for r in results if r['type'] == qtype]
        if not type_cases:
            continue
        passed = sum(1 for r in type_cases if r['passed'])
        print(f'  {qtype:10s}: {passed}/{len(type_cases)} 通过 ({passed/len(type_cases)*100:.0f}%)')

    # 失败的用例
    failed = [r for r in results if not r['passed']]
    if failed:
        print(f'\n  ── 未通过 ({len(failed)} 题) ──')
        for r in failed:
            print(f'  FAIL #{r["id"]:02d} "{r["question"]}"')
            print(f'     预期: {r["expected_sections"]}')

    print('\n' + '=' * 65)

    return {
        'config': {'top_k': top_k, 'test_set': test_set_path},
        'summary': {
            'total': n,
            'hit_at_1': hit_ranks[1],
            'hit_at_3': hit_ranks[3],
            'hit_at_5': hit_ranks[5],
            'hit_at_8': hit_ranks[8],
            'hit_at_1_rate': hit_ranks[1] / n,
            'hit_at_3_rate': hit_ranks[3] / n,
            'hit_at_5_rate': hit_ranks[5] / n,
            'hit_at_8_rate': hit_ranks[8] / n,
            'mrr': mrr,
            'ndcg_at_5': avg_ndcg,
            'avg_retrieval_ms': total_time / n * 1000
        },
        'details': results
    }


def main():
    parser = argparse.ArgumentParser(description='RAG 检索精度评估')
    parser.add_argument('--test-set', default=None,
                        help='测试集 JSON 文件路径（默认: tests/rag_test_set.json）')
    parser.add_argument('--top-k', type=int, default=8,
                        help='检索数量 (默认: 8)')
    parser.add_argument('--output', default=None,
                        help='输出结果到 JSON 文件')
    args = parser.parse_args()

    test_set_path = args.test_set or str(BACKEND_DIR / 'tests' / 'rag_test_set.json')

    if not os.path.exists(test_set_path):
        print(f'错误: 测试集文件不存在: {test_set_path}')
        sys.exit(1)

    report = evaluate(test_set_path, top_k=args.top_k)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f'\n结果已保存到: {args.output}')


if __name__ == '__main__':
    main()
