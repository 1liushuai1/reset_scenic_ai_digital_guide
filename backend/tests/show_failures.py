#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查看评估结果中的失败用例"""
import json
import sys
import argparse
from pathlib import Path

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def main():
    parser = argparse.ArgumentParser(description='查看评估失败用例')
    parser.add_argument('result_file', nargs='?',
                        default='tests/baseline_answer.json',
                        help='评估结果 JSON 文件 (默认: tests/baseline_answer.json)')
    parser.add_argument('--category', '-c', default=None, help='按类别筛选')
    parser.add_argument('--mode', '-m', choices=['retrieval', 'answer', 'all'],
                        default='answer', help='查看哪类失败 (默认: answer)')
    parser.add_argument('--limit', '-n', type=int, default=0, help='最多显示条数')
    args = parser.parse_args()

    result_path = Path(args.result_file)
    if not result_path.is_absolute():
        result_path = Path.cwd() / result_path

    if not result_path.exists():
        print(f'错误: 文件不存在: {result_path}')
        sys.exit(1)

    with open(result_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 收集失败用例
    failures = []

    if args.mode in ('retrieval', 'all') and data.get('retrieval'):
        for d in data['retrieval']['details']:
            if not d['passed']:
                failures.append({
                    'id': d['id'],
                    'type': 'retrieval',
                    'category': '-',
                    'question': d['question'],
                    'score': d.get('first_hit_rank', 'N/A'),
                    'expected': str(d.get('expected_sections', '')),
                    'actual': str(d.get('retrieved_sections', []))
                })

    if args.mode in ('answer', 'all') and data.get('answer_quality'):
        for d in data['answer_quality']['details']:
            if not d['passed']:
                failures.append({
                    'id': d['id'],
                    'type': 'answer',
                    'category': d.get('category', '-'),
                    'question': d['question'],
                    'score': d.get('final_score', 0),
                    'expected': d.get('expected_answer', ''),
                    'actual': d.get('rag_response', '')
                })

    # 筛选
    if args.category:
        failures = [f for f in failures if f['category'] == args.category]

    if args.limit:
        failures = failures[:args.limit]

    print(f'失败用例: {len(failures)} 条')
    print('=' * 70)

    for i, f in enumerate(failures, 1):
        print(f'\n[{i}] #{f["id"]} | {f["type"]:10s} | {f["category"]:8s} | 得分: {f["score"]}')
        print(f'  问题: {f["question"]}')
        if f['type'] == 'retrieval':
            print(f'  预期章节: {f["expected"]}')
            print(f'  实际检索: {f["actual"][:200]}')
        else:
            print(f'  预期答案: {f["expected"][:120]}')
            print(f'  实际回答: {f["actual"][:200]}')

    print(f'\n共 {len(failures)} 条失败用例')


if __name__ == '__main__':
    main()
