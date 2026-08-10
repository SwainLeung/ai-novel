#!/usr/bin/env python3
"""chapter_wordcount_checker.py - 章节字数检查脚本"""

import os
import re
import sys
from pathlib import Path
from typing import Dict, List


def count_words(text, include_punctuation=False):
    """统计中文文本字数"""
    if not text:
        return 0
    
    # Remove Markdown markers
    cleaned = re.sub(r'\s*#[^\n]*', '', text)
    cleaned = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', cleaned)
    cleaned = re.sub(r'\*(.*?)\*', r'\1', cleaned)
    cleaned = re.sub(r'\*\*(.*?)\*\*', r'\1', cleaned)
    cleaned = re.sub(r'~~(.*?)~~', r'\1', cleaned)
    cleaned = re.sub(r'`(.*?)`', r'\1', cleaned)
    
    # Count Chinese characters
    chinese_chars = re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]', cleaned)
    result = len(chinese_chars)
    
    if include_punctuation:
        punctuation = re.findall(r"[，。！？；：\"'（）《》…·]", cleaned)
        result += len(punctuation)
    
    return result


def extract_text_from_md(file_path):
    """从 Markdown 章节文件中提取正文内容"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        raise IOError('读取文件失败: ' + str(e))
    
    lines = content.split('\n')
    content_start = 0
    
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('#') and '章' in stripped:
            continue
        if not stripped or stripped.startswith('- ') or stripped.startswith('##'):
            continue
        if content_start == 0 and stripped and not stripped.startswith('#'):
            content_start = i
    
    main_lines = lines[content_start:]
    main_content = '\n'.join([l for l in main_lines if l.strip() and not l.lstrip().startswith('- ')])
    
    return main_content


def check_single_file(file_path, min_words=2000):
    """检查单个文件的字数"""
    path = Path(file_path)
    
    if not path.exists():
        return {
            'file': file_path,
            'exists': False,
            'word_count': 0,
            'status': 'error',
            'message': '文件不存在'
        }
    
    try:
        text = extract_text_from_md(path)
        word_count = count_words(text)
        
        status = 'pass' if word_count >= min_words else 'fail'
        icon = chr(10003) if status == 'pass' else chr(10060)
        
        return {
            'file': file_path,
            'exists': True,
            'word_count': word_count,
            'min_required': min_words,
            'status': status,
            'message': '字数: ' + str(word_count) + ' (' + icon + ' 达标/不足)'
        }
    except Exception as e:
        return {
            'file': file_path,
            'exists': True,
            'word_count': 0,
            'status': 'error',
            'message': '解析错误: ' + str(e)[:100]
        }


def check_directory(directory, pattern='第*.md', min_words=2000):
    """检查目录下所有符合模式的章节文件"""
    dir_path = Path(directory)
    
    if not dir_path.exists():
        print('错误: 目录不存在 - ' + directory)
        return []
    
    chapter_files = sorted(dir_path.glob(pattern))
    results = []
    
    for chapter_file in chapter_files:
        result = check_single_file(str(chapter_file), min_words)
        results.append(result)
    
    return results


def print_report(results, min_words=2000):
    """打印检查报告"""
    if not results:
        print('没有找到章节文件')
        return
    
    total = len(results)
    passed = sum(1 for r in results if r.get('status') == 'pass')
    failed = sum(1 for r in results if r.get('status') == 'fail')
    errors = sum(1 for r in results if r.get('status') == 'error')
    total_words = sum(r['word_count'] for r in results if r.get('exists'))
    
    print('=' * 60)
    print('章节字数检查报告')
    print('=' * 60)
    print('总计: ' + str(total) + ' 章 | ' + str(passed) + ' 章达标 | ' + str(failed) + ' 章不足 | ' + str(errors) + ' 章错误 | 总字数: ' + str(total_words))
    print('=' * 60)
    
    if failed > 0:
        print('\n' + '有 ' + str(failed) + ' 章字数不足 ' + str(min_words) + ' 字，建议扩充:')
        print('  • 添加细节描写（环境、心理、动作）')
        print('  • 增加对话场景（目标：每章 >=30% 对话比例）')
        print('  • 扩展人物内心活动和背景故事')
        print('  • 插入冲突事件或悬念钩子')
    
    print('\n详细报告:')
    for r in results:
        if not r.get('exists'):
            print('  ' + r['file'] + ': ' + r['message'])
        else:
            icon = chr(10003) if r['status'] == 'pass' else (chr(10060) if r['status'] == 'fail' else chr(10060))
            print('  ' + icon + ' ' + str(Path(r['file']).name) + ': ' + r['message'])


def main():
    """主函数入口"""
    if len(sys.argv) < 2:
        print('用法:')
        print('  检查单个章节: python chapter_wordcount_checker.py <章节文件路径> [最小字数]')
        print('  检查所有章节: python chapter_wordcount_checker.py --all <目录路径> [最小字数]')
        print('')
        print('示例:')
        print('  python chapter_wordcount_checker.py novels/story/第01章.md')
        print('  python chapter_wordcount_checker.py novels/story/第01章.md 3500')
        print('  python chapter_wordcount_checker.py --all novels/story/')
        print('  python chapter_wordcount_checker.py --all novels/story/ 3500')
        return
    
    if sys.argv[1] == '--all':
        if len(sys.argv) < 3:
            print('错误: 使用 --all 时需要指定目录路径')
            return
        
        directory = sys.argv[2]
        min_words = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
        
        results = check_directory(directory, min_words=min_words)
        print_report(results, min_words)
    else:
        file_path = sys.argv[1]
        min_words = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
        
        result = check_single_file(file_path, min_words)
        print_report([result], min_words)


if __name__ == '__main__':
    main()
