#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
灵山胜境 RAG 全链路评估脚本
用法:
  python tests/evaluate_full.py                          # 默认测试集 + top_k=8
  python tests/evaluate_full.py --test-set tests/ling_shan_test_full.json
  python tests/evaluate_full.py --mode retrieval         # 仅检索精度
  python tests/evaluate_full.py --mode answer            # 仅答案质量
  python tests/evaluate_full.py --output baseline.json   # 保存结果
"""

import json
import os
import sys
import time
import math
import argparse
from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher

# Windows GBK 兼容
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Django 环境
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'scenic_ai_digital_guide.settings')
os.environ['HF_HOME'] = str(BACKEND_DIR / 'huggingface')
os.environ['HF_HUB_OFFLINE'] = '1'

import django
django.setup()

from rag_service import get_rag_service


# ======================== 工具函数 ========================

def load_test_set(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


def is_relevant(chunk_text: str, expected_sections: list) -> bool:
    for section in expected_sections:
        if f'【{section}】' in chunk_text:
            return True
    return False


def compute_ndcg(relevances: list, k: int) -> float:
    dcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(relevances[:k]))
    ideal = sorted(relevances, reverse=True)
    idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ideal[:k]))
    return dcg / idcg if idcg > 0 else 0.0


def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def keyword_score(response: str, keywords: list) -> float:
    if not keywords:
        return 1.0
    response_lower = response.lower()
    matched = [kw for kw in keywords if kw.lower() in response_lower]
    return len(matched) / len(keywords)


# ======================== 评估核心 ========================

def eval_retrieval(service, test_cases: list, top_k: int = 8) -> dict:
    """检索精度评估：查得准不准"""
    print(f'\n{"="*65}')
    print(f'  [1/2] 检索精度评估 (top_k={top_k})')
    print(f'{"="*65}')

    hit_ranks = {1: 0, 3: 0, 5: 0, 8: 0}
    mrr_sum = 0.0
    ndcg_scores = []
    details = []
    total_time = 0.0

    for case in test_cases:
        question = case['question']
        expected = case.get('expected_sections', [])

        q_start = time.time()
        retrieved = service.query(question, top_k=top_k)
        q_time = time.time() - q_start
        total_time += q_time

        relevance_list = []
        first_hit = None

        for i, r in enumerate(retrieved):
            rank = i + 1
            rel = 1 if is_relevant(r['document'], expected) else 0
            relevance_list.append(rel)
            if rel and first_hit is None:
                first_hit = rank

        for k in hit_ranks:
            if any(relevance_list[:k]):
                hit_ranks[k] += 1

        if first_hit:
            mrr_sum += 1.0 / first_hit

        ndcg = compute_ndcg(relevance_list, min(5, len(relevance_list)))
        ndcg_scores.append(ndcg)

        symbol = 'PASS' if first_hit else 'FAIL'
        print(f'  [{symbol}] R#{case["id"]:>3s} | {case["difficulty"]:6s} | '
              f'首中:{str(first_hit or "-"):>3s} | {question[:50]}')

        details.append({
            'id': case['id'],
            'question': question,
            'expected_sections': expected,
            'first_hit_rank': first_hit,
            'passed': first_hit is not None,
            'retrieval_time_ms': int(q_time * 1000),
            'retrieved_sections': [
                {'rank': i+1, 'relevant': bool(relevance_list[i]),
                 'distance': round(r.get('distance', 0), 4),
                 'preview': r['document'][:80]}
                for i, r in enumerate(retrieved[:5])
            ]
        })

    n = len(test_cases)
    print(f'\n  样本数: {n} | 平均检索: {total_time/n*1000:.0f}ms')
    print(f'  Hit@1={hit_ranks[1]/n*100:.1f}%  Hit@3={hit_ranks[3]/n*100:.1f}%  '
          f'Hit@5={hit_ranks[5]/n*100:.1f}%  Hit@8={hit_ranks[8]/n*100:.1f}%')
    print(f'  MRR={mrr_sum/n:.4f}  NDCG@5={sum(ndcg_scores)/n:.4f}')

    return {
        'hit_at_1': hit_ranks[1], 'hit_at_3': hit_ranks[3],
        'hit_at_5': hit_ranks[5], 'hit_at_8': hit_ranks[8],
        'hit_at_1_rate': hit_ranks[1] / n,
        'hit_at_3_rate': hit_ranks[3] / n,
        'hit_at_5_rate': hit_ranks[5] / n,
        'hit_at_8_rate': hit_ranks[8] / n,
        'mrr': mrr_sum / n,
        'ndcg_at_5': sum(ndcg_scores) / n,
        'avg_retrieval_ms': total_time / n * 1000,
        'details': details
    }


def eval_answer_quality(service, test_cases: list) -> dict:
    """答案质量评估：答得对不对"""
    print(f'\n{"="*65}')
    print(f'  [2/2] 答案质量评估')
    print(f'{"="*65}')

    passed_count = 0
    category_stats = defaultdict(lambda: {'total': 0, 'passed': 0, 'scores': []})
    details = []
    total_time = 0.0

    for case in test_cases:
        question = case['question']
        expected_answer = case['expected_answer']
        keywords = case['keywords']
        category = case['category']

        print(f'  #{case["id"]:>3s} | {category:8s} | {question[:50]}...', end=' ', flush=True)

        q_start = time.time()
        try:
            rag_response = service.answer_question(question)
        except Exception as e:
            rag_response = f'[ERROR] {e}'
        q_time = time.time() - q_start
        total_time += q_time

        sim = text_similarity(rag_response, expected_answer)
        ks = keyword_score(rag_response, keywords)
        score = sim * 0.6 + ks * 0.4
        passed = score >= 0.4

        if passed:
            passed_count += 1
            print(f'PASS ({score:.2f})')
        else:
            print(f'FAIL ({score:.2f})')

        category_stats[category]['total'] += 1
        category_stats[category]['scores'].append(score)
        if passed:
            category_stats[category]['passed'] += 1

        details.append({
            'id': case['id'],
            'question': question,
            'category': category,
            'expected_answer': expected_answer,
            'rag_response': rag_response,
            'similarity': round(sim, 4),
            'keyword_match_rate': round(ks, 4),
            'final_score': round(score, 4),
            'passed': passed,
            'answer_time_ms': int(q_time * 1000)
        })

    n = len(test_cases)
    avg_score = sum(d['final_score'] for d in details) / n

    print(f'\n  样本数: {n} | 通过: {passed_count} | 通过率: {passed_count/n*100:.1f}%')
    print(f'  平均分: {avg_score:.4f} | 平均耗时: {total_time/n*1000:.0f}ms')

    print(f'\n  按类别:')
    for cat in sorted(category_stats.keys()):
        s = category_stats[cat]
        cat_avg = sum(s['scores']) / len(s['scores'])
        print(f'    {cat:10s}  {s["passed"]:2d}/{s["total"]:2d}  '
              f'通过率={s["passed"]/s["total"]*100:5.1f}%  均分={cat_avg:.3f}')

    return {
        'total': n, 'passed': passed_count, 'failed': n - passed_count,
        'pass_rate': passed_count / n * 100,
        'avg_score': avg_score,
        'avg_answer_ms': total_time / n * 1000,
        'category_stats': {cat: {
            'total': s['total'], 'passed': s['passed'],
            'pass_rate': s['passed']/s['total']*100,
            'avg_score': sum(s['scores'])/len(s['scores'])
        } for cat, s in category_stats.items()},
        'details': details
    }


def run_full_evaluation(test_set_path: str, top_k: int = 8,
                        mode: str = 'full') -> dict:
    """运行完整评估"""
    print(f'\n{"="*65}')
    print(f'  灵山胜境 RAG 全链路评估')
    print(f'  测试集: {Path(test_set_path).name}')
    print(f'  模式: {mode}')
    print(f'{"="*65}')

    # 加载测试集
    data = load_test_set(test_set_path)
    test_cases = data['test_cases']
    print(f'\n  测试用例: {len(test_cases)} 条 | 来源: {data["__meta__"]["name"]}')

    # 统计
    cats = defaultdict(int)
    diffs = defaultdict(int)
    for c in test_cases:
        cats[c.get('category', '?')] += 1
        diffs[c.get('difficulty', '?')] += 1
    print(f'  类别: {dict(cats)}')
    print(f'  难度: {dict(diffs)}')

    # 初始化 RAG
    print(f'\n  初始化 RAG 服务...')
    service = get_rag_service()
    print(f'  ChromaDB: {service.collection.name} ({service.collection.count()} 块)')

    report = {
        'test_set': Path(test_set_path).name,
        'top_k': top_k,
        'total_questions': len(test_cases),
        'retrieval': None,
        'answer_quality': None
    }

    if mode in ('retrieval', 'full'):
        report['retrieval'] = eval_retrieval(service, test_cases, top_k=top_k)

    if mode in ('answer', 'full'):
        report['answer_quality'] = eval_answer_quality(service, test_cases)

    # 汇总
    print(f'\n{"="*65}')
    print(f'  评估完成')
    print(f'{"="*65}')

    return report


def main():
    parser = argparse.ArgumentParser(description='灵山胜境 RAG 全链路评估')
    parser.add_argument('--test-set', default=None,
                        help='测试集 JSON 路径（默认: tests/ling_shan_test_full.json）')
    parser.add_argument('--top-k', type=int, default=8,
                        help='检索数量 (默认: 8)')
    parser.add_argument('--mode', choices=['retrieval', 'answer', 'full'],
                        default='full', help='评估模式 (默认: full)')
    parser.add_argument('--output', default=None,
                        help='输出结果 JSON 文件路径')
    parser.add_argument('--compare', default=None,
                        help='对比之前的基线结果 JSON 文件')
    args = parser.parse_args()

    test_set_path = args.test_set or str(BACKEND_DIR / 'tests' / 'ling_shan_test_full.json')
    if not os.path.exists(test_set_path):
        print(f'错误: 测试集不存在: {test_set_path}')
        sys.exit(1)

    report = run_full_evaluation(test_set_path, top_k=args.top_k, mode=args.mode)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f'\n结果已保存: {args.output}')

    if args.compare and os.path.exists(args.compare):
        print(f'\n{"="*65}')
        print(f'  与基线对比')
        print(f'{"="*65}')
        with open(args.compare, 'r', encoding='utf-8') as f:
            baseline = json.load(f)

        if report.get('retrieval') and baseline.get('retrieval'):
            r1, r2 = baseline['retrieval'], report['retrieval']
            print(f'\n  检索精度变化:')
            for k in ['hit_at_1_rate', 'hit_at_3_rate', 'hit_at_5_rate', 'mrr', 'ndcg_at_5']:
                v1 = r1[k]
                v2 = r2[k]
                delta = v2 - v1
                arrow = '+' if delta > 0 else ('-' if delta < 0 else '=')
                print(f'    {k:20s}: {v1:.4f} -> {v2:.4f}  ({arrow}{abs(delta):.4f})')

        if report.get('answer_quality') and baseline.get('answer_quality'):
            a1, a2 = baseline['answer_quality'], report['answer_quality']
            print(f'\n  答案质量变化:')
            for k in ['pass_rate', 'avg_score']:
                v1 = a1[k]
                v2 = a2[k]
                delta = v2 - v1
                arrow = '+' if delta > 0 else ('-' if delta < 0 else '=')
                print(f'    {k:20s}: {v1:.2f} -> {v2:.2f}  ({arrow}{abs(delta):.2f})')


if __name__ == '__main__':
    main()
