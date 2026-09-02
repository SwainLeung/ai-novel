#!/usr/bin/env python3
"""
NovelDB — 统一数据模型层
封装小说项目的所有JSON文件存储，提供一致的 CRUD 接口。
用法:
    from noveldb import NovelDB
    db = NovelDB()
    db.get_chapter(1)       # → dict
    db.save_chapter(1, ...) # → bool
    db.get_world()          # → dict
"""
import json, os, re, time
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
if str(SCRIPTS_DIR) not in __import__('sys').path:
    __import__('sys').path.insert(0, str(SCRIPTS_DIR))
from project_context import resolve_context
from nwd_utils import iter_chapter_files, parse_chapter_filename

class NovelDB:
    """统一数据访问层"""

    def __init__(self, base_dir=None, project_id=None, project_root=None):
        if base_dir:
            self.base = Path(base_dir)
            self.context = None
            self.project_id = project_id or "legacy-base"
        else:
            context = resolve_context(project_id, project_root=project_root)
            self.project_id = context.project_id
            self.context = context
            self.base = context.project_root / "build" if context.layout == "legacy-root" else context.project_root
        self._cache = {}  # in-memory cache {path: (data, mtime)}
        self._init_paths()

    def _init_paths(self):
        if self.context is not None:
            c = self.context
            self.CHAPTERS = c.chapters_dir
            self.OUTPUT_STATS = c.stats_dir
            self.OUTPUT_DIR = c.output_dir
            self.SCRIPTS = c.scripts_dir
            self._files = {
                'world': c.world_file,
                'characters': c.characters_file,
                'framing': c.framing_file,
                'arc_outline': c.arc_file,
                'macro_arch': c.pages_dir / (f"{c.project_id}__macro-architecture.json" if c.canonical_naming else "macro-architecture.json"),
                'plot_threads': c.thread_file,
                'volume_outline': c.volume_file,
                'initial_blueprint': c.pages_dir / f"{c.project_id}__initial-blueprint-candidates.json",
                'settings': c.settings_file,
                'published': c.published_file,
                'sync_tracker': c.sync_tracker_file,
                'memory_bank': c.memory_bank_file,
            }
            return
        b = self.base
        self.CHAPTERS = b / "content" / "chapters"
        self.OUTPUT_STATS = b / "output" / "stats"
        self.OUTPUT_DIR = b / "output"
        self.SCRIPTS = b / "scripts"

        # JSON 数据文件
        self._files = {
            'world': b / "dict" / "world.json",
            'characters': b / "dict" / "characters.json",
            'framing': b / "pages" / "framing.json",
            'arc_outline': b / "pages" / "arc-outline.json",
            'macro_arch': b / "pages" / "macro-architecture.json",
            'plot_threads': b / "pages" / "plot-threads.json",
            'volume_outline': b / "pages" / "volume-outline.json",
            'settings': b / "settings.json",
            'published': b / "workspace" / ".published.json",
            'sync_tracker': b / "workspace" / ".sync_tracker.json",
            'memory_bank': b / "workspace" / "memory_bank.json",
        }

    # ═══════════════════════════════════════
    # 通用 JSON 读写
    # ═══════════════════════════════════════

    def _read_json(self, key, default=None):
        """读取 JSON 文件（带缓存）"""
        path = self._files.get(key)
        if not path or not path.exists():
            return default if default is not None else {}
        mtime = path.stat().st_mtime
        cached = self._cache.get(key)
        if cached and cached[1] == mtime:
            return cached[0]
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            self._cache[key] = (data, mtime)
            return data
        except:
            return default if default is not None else {}

    def _write_json(self, key, data):
        """写入 JSON 文件（自动建目录）"""
        path = self._files.get(key)
        if not path:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )
        self._cache[key] = (data, time.time())
        return True

    def clear_cache(self):
        self._cache = {}

    # ═══════════════════════════════════════
    # 世界观 / 设定
    # ═══════════════════════════════════════

    def get_world(self):
        """获取完整世界观（合并 world.json + framing.json）"""
        world = self._read_json('world', {})
        framing = self._read_json('framing', {})
        return {
            **world,
            'framing': framing.get('framing', {}),
            'stage_groups': framing.get('stage_groups', []),
            'power_system': world.get('power_system', framing.get('power_system', {})),
            'map_tiers': world.get('world_structure', {}).get('tiers', framing.get('map_tiers', [])),
        }

    def save_world(self, data):
        return self._write_json('world', data)

    def get_characters(self):
        return self._read_json('characters', {})

    def save_characters(self, data):
        return self._write_json('characters', data)

    # ═══════════════════════════════════════
    # 章节
    # ═══════════════════════════════════════

    def get_chapter(self, chapter_num):
        """读取单章 .nwd 文件"""
        path = self.context.existing_chapter_file(chapter_num) if self.context else self.CHAPTERS / f"ch{chapter_num:03d}.nwd"
        if not path.exists():
            return None
        raw = path.read_text(encoding='utf-8')
        parsed = self._parse_nwd(raw, chapter_num)
        return parsed

    def save_chapter(self, chapter_num, content, label=''):
        """保存单章（自动建版本快照）"""
        path = self.context.chapter_file(chapter_num) if self.context else self.CHAPTERS / f"ch{chapter_num:03d}.nwd"
        path.parent.mkdir(parents=True, exist_ok=True)
        # 版本备份
        version_id = ''
        if path.exists():
            version_id = self._save_version(chapter_num, path.read_text(encoding='utf-8'), label or f'v{datetime.now():%Y%m%d%H%M%S}')
        path.write_text(content, encoding='utf-8')
        return version_id

    def get_chapter_list(self, start=1, end=2000):
        """获取章节摘要列表"""
        chapters = []
        for ch in range(start, min(end+1, 2001)):
            cf = self.get_chapter(ch)
            if cf:
                chapters.append(cf['summary'])
            else:
                chapters.append({'chapter': ch, 'exists': False})
        return chapters

    def get_chapter_tree(self, max_chapters=50):
        """获取卷→篇→章三级结构"""
        outline = self._read_json('arc_outline', {})
        source_volumes = outline.get('volumes', outline.get('arcs', []))
        if not source_volumes and self.context and self.context.canonical_naming:
            blueprint = self._read_json('initial_blueprint', {})
            source_volumes = [
                {
                    'title': volume.get('title', f"第{volume.get('volume', '?')}卷"),
                    'parts': [{'title': '候选粗纲', 'chapter_range': volume.get('chapter_range', [0, 0])}],
                }
                for volume in blueprint.get('volumes', [])
            ]
        tree = []  # list of volumes
        for vol in source_volumes:
            parts_data = []  # list of parts within this volume
            for part in vol.get('parts', vol.get('stages', [])):
                cr = part.get('chapter_range', [0, 0])
                chapters = []
                for ch in range(cr[0], min(cr[1]+1, cr[0]+max_chapters)):
                    cf = self.get_chapter(ch)
                    if cf:
                        chapters.append(cf['summary'])
                parts_data.append({
                    'title': part['title'],
                    'chapter_range': cr,
                    'written': len(chapters),
                    'planned': cr[1]-cr[0]+1,
                    'chapters': chapters,
                })
            tree.append({'title': vol['title'], 'parts': parts_data})
        return tree

    # ═══════════════════════════════════════
    # 审核 / 质量
    # ═══════════════════════════════════════

    def review_chapter(self, chapter_num):
        """全维度审核单章"""
        cf = self.get_chapter(chapter_num)
        if not cf:
            return {'error': '章节不存在'}
        body = cf['body']
        full = cf['raw']
        cn = cf['cn_chars']
        meta = cf['meta']

        # 1. 字数检查
        word_issues = []
        if cn < 2000:
            word_issues.append({'level': 'ERROR', 'msg': f'字数不足: {cn}<2000'})
        elif cn < 2500:
            word_issues.append({'level': 'WARNING', 'msg': f'字数偏低: {cn}<2500'})

        # 2. 对话检测
        dialog_blocks = re.findall(r'"[^"]*"|[\u201c][^\u201d]*[\u201d]', body)
        dialog_chars = sum(len(m) for m in dialog_blocks)
        dialog_pct = round(dialog_chars / max(len(body), 1) * 100, 1)
        dialog_issues = []
        if dialog_pct < 8:
            dialog_issues.append({'level': 'ERROR', 'msg': f'对话占比极低: {dialog_pct}%<8%'})
        elif dialog_pct < 15:
            dialog_issues.append({'level': 'WARNING', 'msg': f'对话占比偏低: {dialog_pct}%<15%'})

        # 3. 爽点检测
        pleasure_types = []
        pleasure_keywords = {
            '打脸': ['打脸', '震惊', '哑口无言', '目瞪口呆'],
            '升级': ['突破', '晋升', '进阶', '达到'],
            '获得宝物': ['获得', '捡到', '夺取', '收获', '得到'],
            '身份揭晓': ['原来他就是', '真实身份', '隐藏实力'],
            '对决高潮': ['决斗', '对战', '一战', '分出'],
            '顿悟': ['顿悟', '明悟', '恍然大悟', '终于明白'],
        }
        for ptype, kws in pleasure_keywords.items():
            if any(kw in body for kw in kws):
                pleasure_types.append(ptype)

        # 4. 章末钩子检测
        end_text = body[-400:]
        hook_types = {
            '悬念断裂': ['突然', '就在这时', '万万没想到', '一道', '剧烈'],
            '信息揭晓': ['原来', '真相', '他终于', '这背后竟然'],
            '新威胁': ['危险', '一股气息', '杀意', '危机'],
            '悬念提问': ['接下来怎么办', '等待他的是', '究竟'],
            '变化突破': ['突破', '晋升', '觉醒', '蜕变'],
            '秘密泄露': ['秘密被', '隐藏', '不为人知'],
            '情感冲击': ['泪水', '拥抱', '离别', '再也不'],
        }
        found_hooks = []
        for htype, pats in hook_types.items():
            if any(p in end_text for p in pats):
                found_hooks.append(htype)

        # 5. 节奏分析
        paragraphs = [p for p in body.split('\n\n') if len(p.strip()) > 10]
        para_lens = [len(p) for p in paragraphs]
        avg_para = round(sum(para_lens)/max(len(para_lens),1))
        long_paras = sum(1 for pl in para_lens if pl > 300)
        short_paras = sum(1 for pl in para_lens if pl < 50)
        tension_alt = sum(1 for i in range(1, len(para_lens)) 
                          if (para_lens[i] < 80 and para_lens[i-1] > 150) 
                          or (para_lens[i] > 150 and para_lens[i-1] < 80))

        # 6.5 朱雀AI检测模式分析
        zhuque_results = {}
        zhuque_total = 0
        
        zhuque_patterns = [
            ('一级·推理词', ['试图', '这意味着', '也就是说', '综上所述', '显而易见', '不禁'], 10, 0),
            ('一级·描写三板斧', ['仿佛', '如同', '宛若', '映入眼帘'], 10, 0),
            ('一级·连接词堆砌', ['因此', '然而', '不过', '随着'], 8, 3),
            ('二级·不确定性', ['似乎', '好像', '某种', '一定程度'], 5, 2),
            ('二级·情绪标签', ['感到', '觉得', '意识到（情绪）'], 5, 3),
            ('二级·比较结构', ['一般（接形容词）', '一样（接比喻）'], 5, 3),
        ]
        
        for name, words, weight, threshold in zhuque_patterns:
            hits = sum(body.count(w) for w in words)
            if hits > threshold:
                penalty = (hits - threshold) * weight
                zhuque_total += penalty
                zhuque_results[name] = {'hits': hits, 'penalty': penalty}
        
        zhuque_total += 15 if all(abs(l - sum(para_lens)/max(len(para_lens),1)) < 30 for l in para_lens) else 0  # 段落太均匀罚分

        # 6. Skill 合规检查（基于 SKILL.md 量化规则）
        ai_pattern_words = ['试图', '仿佛', '如同', '映入眼帘', '一般', '宛若']
        ai_enum_patterns = [r'第[一二三四五六七八九十]+[、.．]', r'第一[，,]', r'第二[，,]', r'第三[，,]']
        ai_transition_words = ['这意味着', '也就是说', '因此', '综上所述', '显而易见']

        skill_checks = []
        # 字数达标
        skill_checks.append({'id': 'word_count', 'label': '字数达标(2000-3000)', 'pass_': 2000 <= cn <= 3000})
        # 对话率达标
        skill_checks.append({'id': 'dialog', 'label': '对话占比≥15%', 'pass_': dialog_pct >= 15})
        # 章末钩子
        skill_checks.append({'id': 'hook', 'label': '有章末钩子', 'pass_': len(found_hooks) > 0})
        # 爽点
        skill_checks.append({'id': 'pleasure', 'label': '有爽点≥1个', 'pass_': len(pleasure_types) > 0})
        # AI 模式词
        ai_word_hits = sum(1 for w in ai_pattern_words if w in body)
        skill_checks.append({'id': 'ai_words', 'label': '无AI模式化用词', 'pass_': ai_word_hits == 0, 'detail': f'命中{ai_word_hits}个' if ai_word_hits else ''})
        # 枚举结构
        enum_hits = sum(1 for p in ai_enum_patterns if re.search(p, body[:500]))
        skill_checks.append({'id': 'enum', 'label': '无AI枚举结构', 'pass_': enum_hits == 0, 'detail': f'检测到序号枚举' if enum_hits else ''})
        # 推理过渡词
        trans_hits = sum(1 for w in ai_transition_words if w in body)
        skill_checks.append({'id': 'transition', 'label': '无推理过渡词', 'pass_': trans_hits == 0, 'detail': f'命中{trans_hits}个' if trans_hits else ''})
        # 节奏变化
        skill_checks.append({'id': 'rhythm', 'label': '有张力切换(节奏变化)', 'pass_': tension_alt >= 1})
        # 长段落控制
        long_ratio = long_paras / max(len(paragraphs), 1)
        skill_checks.append({'id': 'long_para', 'label': '长段落≤30%', 'pass_': long_ratio <= 0.3, 'detail': f'{long_paras}/{len(paragraphs)}段' if long_paras else ''})
        # 口语化（语气词）
        tone_words = ['了', '嘛', '呗', '啊', '呢', '哈', '嗐', '得嘞', '好家伙']
        tone_hits = sum(1 for w in tone_words if w in body[-500:])
        skill_checks.append({'id': 'tone', 'label': '有口语化表达(语气词)', 'pass_': tone_hits >= 3, 'detail': f'{tone_hits}处' if tone_hits else ''})

        skill_passed = sum(1 for c in skill_checks if c['pass_'])
        skill_total = len(skill_checks)

        # 7. 风格专项检测：无厘头点 + 弄巧成拙阶段 + 诛心阶段

        # 无厘头点检测
        wulitou_keywords = ['离谱', '什么鬼', '这都行', '还能这样', '笑死', '搞笑', '夸张', '瞎搞', '胡来', '闹哪样', '整哪出', '太离谱了', '疯了吧']
        wulitou_points = [kw for kw in wulitou_keywords if kw in body]
        
        # 弄巧成拙阶段检测
        mod5 = chapter_num % 5
        if mod5 == 0:
            nongzhuo_stage = '成巧'
            nongzhuo_desc = '第5章·反转时刻：该收反转了'
        elif mod5 == 1:
            nongzhuo_stage = '弄拙-开局'
            nongzhuo_desc = '第1章·埋坑：主角开始犯傻'
        elif mod5 == 2:
            nongzhuo_stage = '弄拙-发酵'
            nongzhuo_desc = '第2章·离谱升级：操作越来越夸张'
        elif mod5 == 3:
            nongzhuo_stage = '弄拙-失控'
            nongzhuo_desc = '第3章·局面失控：完全偏离预期'
        else:
            nongzhuo_stage = '弄拙-绝望'
            nongzhuo_desc = '第4章·最低谷：眼看要完蛋'

        # 诛心阶段检测
        zhuxin_keywords = ['布局', '借刀', '算计', '心理战', '不战', '诛心', '借力', '让他自己', '逼他', '诱他', '引他', '设局']
        zhuxin_hits = sum(1 for kw in zhuxin_keywords if kw in body)
        zhuxin_stage = '有诛心' if zhuxin_hits >= 2 else '弱诛心' if zhuxin_hits >= 1 else '无诛心'
        
        # 逃跑/不战斗检测
        escape_keywords = ['跑', '躲', '撤', '溜', '避', '逃', '藏', '闪']
        escape_hits = sum(1 for kw in escape_keywords if kw in body)
        has_escape = escape_hits >= 5

        # 8. 综合评分（整合 skill 检查扣分）
        issues = word_issues + dialog_issues
        zhuque_risk = 'HIGH' if zhuque_total >= 30 else 'MEDIUM' if zhuque_total >= 15 else 'LOW'
        issues.append({'level': {'HIGH': 'ERROR', 'MEDIUM': 'WARNING', 'LOW': 'INFO'}[zhuque_risk], 'msg': f'朱雀AI检测风险: {zhuque_risk} ({zhuque_total}分)'})
        if not found_hooks:
            issues.append({'level': 'WARNING', 'msg': '章末未检测到钩子'})
        if not pleasure_types:
            issues.append({'level': 'INFO', 'msg': '未检测到明显爽点'})
        if long_paras > len(paragraphs) * 0.3:
            issues.append({'level': 'INFO', 'msg': f'长段落偏多 ({long_paras}/{len(paragraphs)})'})
        if ai_word_hits > 0:
            issues.append({'level': 'INFO', 'msg': f'AI模式化用词 {ai_word_hits}处（试图/仿佛/如同等）'})
        if enum_hits > 0:
            issues.append({'level': 'INFO', 'msg': '检测到序号枚举结构（第一/第二等）'})
        if trans_hits > 0:
            issues.append({'level': 'INFO', 'msg': f'AI推理过渡词 {trans_hits}处（这意味着/也就是说等）'})
        if tension_alt == 0:
            issues.append({'level': 'INFO', 'msg': '段落节奏无变化（缺乏张力切换）'})

        score = 100
        for iss in issues:
            if iss['level'] == 'ERROR': score -= 25
            elif iss['level'] == 'WARNING': score -= 10
            else: score -= 5
        score = max(score, 0)

        return {
            'chapter': chapter_num,
            'title': cf['title'],
            'score': score,
            'word_count': cn,
            'dialog_pct': dialog_pct,
            'zhuque_risk': zhuque_risk,
            'dialog_blocks': len(dialog_blocks),
            'pleasure': {
                'count': len(pleasure_types),
                'types': pleasure_types,
            },
            'hooks': {
                'count': len(found_hooks),
                'types': found_hooks,
            },
            'rhythm': {
                'paragraphs': len(paragraphs),
                'avg_para_len': avg_para,
                'long_paras': long_paras,
                'short_paras': short_paras,
                'tension_switches': tension_alt,
            },
            'skill_check': {
                'passed': skill_passed,
                'total': skill_total,
                'pct': round(skill_passed / skill_total * 100, 1),
                'items': skill_checks,
            },
            'style_check': {
                'wulitou': {'count': len(wulitou_points), 'points': wulitou_points[:5]},
                'nongzhuo': {'stage': nongzhuo_stage, 'desc': nongzhuo_desc},
                'zhuxin': {'stage': zhuxin_stage, 'hits': zhuxin_hits},
                'escape': has_escape,
            },
            'issues': issues,
            'status': meta.get('status', 'draft'),
        }

    # ═══════════════════════════════════════
    # 剧情线
    # ═══════════════════════════════════════

    def get_threads(self):
        return self._read_json('plot_threads', {}).get('threads', [])

    def update_thread(self, thread_id, status):
        data = self._read_json('plot_threads', {})
        for t in data.get('threads', []):
            if t.get('id') == thread_id:
                t['status'] = status
                break
        return self._write_json('plot_threads', data)

    # ═══════════════════════════════════════
    # 版本管理
    # ═══════════════════════════════════════

    def _save_version(self, chapter_num, content, label):
        """保存版本快照"""
        vdir = self.context.versions_dir if self.context else self.base / "output" / "versions"
        vdir.mkdir(parents=True, exist_ok=True)
        if self.context:
            vid = self.context.version_file(
                chapter_num, "dashboard", datetime.now().strftime("%Y%m%d%H%M%S")
            ).stem
        else:
            vid = f"ch{chapter_num:03d}_{datetime.now():%Y%m%d%H%M%S}"
        (vdir / f"{vid}.nwd").write_text(content, encoding='utf-8')
        # Save version metadata
        vmeta = self._read_json('version_meta', {})
        if 'versions' not in vmeta:
            vmeta['versions'] = []
        vmeta['versions'].append({
            'version_id': vid,
            'chapter': chapter_num,
            'timestamp': datetime.now().isoformat(),
            'label': label,
            'cn_chars': len(re.findall(r'[\u4e00-\u9fff]', content)),
        })
        return vid

    def get_versions(self, chapter_num):
        vmeta = self._read_json('version_meta', {})
        return [v for v in vmeta.get('versions', []) if v.get('chapter') == chapter_num][-20:]

    def get_published(self, chapter_num=None):
        pub = self._read_json('published', {})
        if chapter_num:
            return pub.get(str(chapter_num))
        return pub

    def publish_chapter(self, chapter_num, version_id):
        """发布指定版本"""
        pub = self._read_json('published', {})
        pub[str(chapter_num)] = version_id
        return self._write_json('published', pub)

    # ═══════════════════════════════════════
    # 同步
    # ═══════════════════════════════════════

    def _mark_synced(self, chapter_num):
        tracker = self._read_json('sync_tracker', {})
        p = self.context.existing_chapter_file(chapter_num) if self.context else self.CHAPTERS / f"ch{chapter_num:03d}.nwd"
        if p.exists():
            tracker[str(chapter_num)] = p.stat().st_mtime
            self._write_json('sync_tracker', tracker)

    def get_unsynced(self):
        tracker = self._read_json('sync_tracker', {})
        unsynced = []
        for nwd in iter_chapter_files(self.CHAPTERS):
            parsed = parse_chapter_filename(nwd)
            if not parsed:
                continue
            ch = parsed[0]
            if nwd.stat().st_mtime > tracker.get(str(ch), 0):
                unsynced.append(ch)
        return unsynced

    # ═══════════════════════════════════════
    # 内部工具
    # ═══════════════════════════════════════

    def _parse_nwd(self, raw, chapter_num):
        """解析 .nwd 文件"""
        result = {'raw': raw, 'chapter': chapter_num}

        # Title
        tm = re.search(r'\[Title\]\n(.+)', raw)
        result['title'] = tm.group(1).strip() if tm else f'第{chapter_num}章'

        # Meta
        meta = {}
        mm = re.search(r'\[ChapterMeta\]\n(.*?)(?=\n\[|\Z)', raw, re.DOTALL)
        if mm:
            for line in mm.group(1).split('\n'):
                if ':' in line:
                    k, v = line.split(':', 1)
                    meta[k.strip()] = v.strip()
        result['meta'] = meta

        # Body
        bm = re.search(r'\[Body\]\n(.*)', raw, re.DOTALL)
        body = bm.group(1).strip() if bm else ''
        result['body'] = body
        result['cn_chars'] = len(re.findall(r'[\u4e00-\u9fff]', body))
        result['file_exists'] = True

        # Dialog percentage
        dl = re.findall(r'"[^"]*"|[\u201c][^\u201d]*[\u201d]', body)
        dp = round(sum(len(m) for m in dl) / max(len(body), 1) * 100, 1)
        result['dialog_pct'] = dp

        # Optimized check
        end_hook = any(kw in body[-400:] for kw in 
            ['突然','难道','接下来','等待','未知','选择','秘密','黑影','改变','召唤','监视','究竟',
             '悄无声息','不安','预兆','不对劲','是谁','怎么回事','倒影'])
        result['has_end_hook'] = end_hook
        result['optimized'] = dp >= 8 and end_hook

        # Summary (for tree display)
        result['summary'] = {
            'chapter': chapter_num,
            'title': result['title'],
            'cn_chars': result['cn_chars'],
            'dialog_pct': dp,
            'has_end_hook': end_hook,
            'optimized': result['optimized'],
            'status': meta.get('status', 'draft'),
        }
        return result

    # ═══════════════════════════════════════
    # 朱雀高亮检测
    # ═══════════════════════════════════════

    def get_highlights(self, chapter_num):
        """返回正文中AI风险词的精确位置和标签，用于前端高亮渲染"""
        cf = self.get_chapter(chapter_num)
        if not cf:
            return {'error': '章节不存在', 'highlights': []}
        raw = cf.get('raw', '')
        bm = re.search(r'\[Body\]\n(.*)', raw, re.DOTALL)
        body = bm.group(1).strip() if bm else ''
        
        # 风险词定义：(标签, 词列表, 风险等级, 颜色)
        # 颜色格式：背景色
        patterns = [
            ('🔴 推理词',     ['试图', '这意味着', '也就是说', '综上所述', '显而易见', '不禁'], '#ffdddd'),
            ('🔴 描写三板斧', ['仿佛', '如同', '宛若', '映入眼帘'], '#ffdddd'),
            ('🔴 连接词堆砌', ['因此', '然而', '不过', '随着'], '#ffe0cc'),
            ('🟡 不确定性',   ['似乎', '好像', '某种', '一定程度'], '#fff4cc'),
            ('🟡 情绪标签',   ['感到', '觉得', '意识到'], '#fff4cc'),
            ('🔴 AI句式·随着', ['随着'], '#ffcccc'),
            ('🔴 AI句式·在X中', ['在其中', '在此过程中'], '#ffcccc'),
            ('🔴 AI句式·对于X', ['对于.*来说'], '#ffcccc'),
            ('🟡 高频副词',   ['突然', '忽然', '终于', '其实', '当然', '确实'], '#ffe0aa'),
            ('🟡 过度因果',   ['因为', '所以', '从而', '故而'], '#ffe0aa'),
            ('🟡 对话标签·说道', ['说道', '回答道', '应道', '答道'], '#ffeedd'),
            ('🟡 对话标签·X问', ['问道', '问他', '问她'], '#ffeedd'),
            ('🟢 口语特征',   ['好家伙', '得嘞', '敢情', '合着', '啥', '咋', '甭', '咯', '嘞', '嘛'], '#ddffdd'),
            ('🟢 破折号',     None, '#ddffdd'),  # 特殊处理：破折号出现频率
            ('🟢 短句冲击',   None, '#ddffdd'),  # 特殊处理：10字以下段落
        ]
        
        highlights = []
        
        # 1. 精确词匹配 + 正则匹配
        import re as re2
        for label, words, color in patterns:
            # 正则表达式类（以.*开头）
            if words and any('.*' in w for w in words):
                for w in words:
                    try:
                        for m in re2.finditer(w, body):
                            highlights.append({
                                'start': m.start(), 'end': m.end(),
                                'word': m.group()[:20],
                                'label': label, 'color': color,
                                'level': 'high' if '🔴' in label else ('medium' if '🟡' in label else 'low'),
                            })
                    except: pass
            elif words is None:
                # 特殊处理
                if '破折号' in label:
                    # 标记破折号位置（好的特征）
                    for m in re2.finditer(r'——', body):
                        highlights.append({
                            'start': m.start(), 'end': m.end(), 'word': '——',
                            'label': '🟢 破折号（人工特征）', 'color': '#ddffdd', 'level': 'low',
                        })
                elif '短句' in label:
                    pass  # 后面统一处理
                continue
            else:
                for w in words:
                    start = 0
                    while True:
                        pos = body.find(w, start)
                        if pos == -1: break
                        highlights.append({
                            'start': pos, 'end': pos + len(w), 'word': w,
                            'label': label, 'color': color,
                            'level': 'high' if '🔴' in label else ('medium' if '🟡' in label else 'low'),
                        })
                        start = pos + 1
        
        # 2. 短句检测（10字以下的段落——好的特征）
        paragraphs = [p.strip() for p in body.split('\n') if p.strip()]
        cum_pos = 0
        for para in paragraphs:
            if para and len(para) < 12 and len(para) > 1:
                p_start = body.find(para, cum_pos)
                if p_start >= 0:
                    highlights.append({
                        'start': p_start, 'end': p_start + len(para),
                        'word': para[:20], 'label': '🟢 短句冲击（人工特征）',
                        'color': '#ddffdd', 'level': 'low',
                    })
                    cum_pos = p_start + 1
        
        # 3. 段落均匀度检测（太均匀=AI特征）
        para_lens_list = [len(p) for p in paragraphs if len(p) > 10]
        if len(para_lens_list) > 3:
            avg_p = sum(para_lens_list)/len(para_lens_list)
            cv_p = (sum((l-avg_p)**2 for l in para_lens_list)/len(para_lens_list))**0.5/avg_p if avg_p>0 else 1
            if cv_p < 0.5:
                highlights.append({
                    'start': 0, 'end': 10,
                    'word': '[段落太均匀]', 'label': f'🔴 段落节奏AI化(CV={cv_p:.2f}<0.5)',
                    'color': '#ffcccc', 'level': 'high',
                })
        
        # 4. 对话标签多样性检测（只有"说道"没有动作标签）
        talk_tags = len(re2.findall(r'说道|回答道|应道|答道', body))
        action_tags = len(re2.findall(r'[哭笑叹摇点摆攥握拍]了[口气头掌拳]|[皱眉咧嘴挑眉]', body))
        if talk_tags > 3 and action_tags < talk_tags / 2:
            highlights.append({
                'start': max(0, len(body)-100), 'end': len(body),
                'word': '[对话标签单一]', 'label': f'🟡 对话标签单一(说道x{talk_tags},动标x{action_tags})',
                'color': '#ffeedd', 'level': 'medium',
            })
        
        # 5. 去重 + 排序
        highlights.sort(key=lambda h: (h['start'], -h['end']))
        deduped = []
        seen = set()
        for h in highlights:
            key = (h['start'], h['end'], h['label'])
            if key not in seen:
                seen.add(key)
                deduped.append(h)
        
        # 限制返回数量（最多200条）
        deduped = deduped[:200]
        
        return {'highlights': deduped, 'body_length': len(body)}

    # ═══════════════════════════════════════
    # Dashboard 构建
    # ═══════════════════════════════════════

    def build_dashboard(self):
        """构建 Dashboard 数据（written = 已优化/已定稿章节，而非文件存在数）"""
        outline = self._read_json('arc_outline', {})
        source_volumes = outline.get('volumes', outline.get('arcs', []))
        if not source_volumes and self.context and self.context.canonical_naming:
            blueprint = self._read_json('initial_blueprint', {})
            source_volumes = [
                {
                    'title': volume.get('title', f"第{volume.get('volume', '?')}卷"),
                    'parts': [{'title': '候选粗纲', 'chapter_range': volume.get('chapter_range', [0, 0])}],
                }
                for volume in blueprint.get('volumes', [])
            ]
        volumes_data = []
        tp = tw = tf = to = 0
        for vol in source_volumes:
            parts_data = []
            for part in vol.get('parts', vol.get('stages', [])):
                cr = part.get('chapter_range', [0, 0])
                planned = cr[1]-cr[0]+1
                chapters = []
                for ch in range(cr[0], min(cr[1]+1, cr[0]+100)):
                    cf = self.get_chapter(ch)
                    if cf:
                        chapters.append(cf['summary'])
                # written = 已优化(有对话+钩子) 或 已定稿 的章节
                optimized = sum(1 for c in chapters if c.get('optimized'))
                finalized = sum(1 for c in chapters if c.get('status') == 'final')
                written = optimized + finalized  # 真实完成数
                tp += planned; tw += written; tf += finalized; to += optimized
                parts_data.append({
                    'title': part['title'],
                    'chapter_range': cr,
                    'planned': planned,
                    'written': written,
                    'finalized': finalized,
                    'optimized': optimized,
                })
            volumes_data.append({'title': vol['title'], 'parts': parts_data})
        # 未同步：只统计前100章范围内最近修改的章节
        unsynced = [ch for ch in self.get_unsynced() if ch <= 100][:20]
        return {
            'volumes': volumes_data,
            'total_planned': tp,
            'total_written': tw,
            'total_final': tf,
            'total_optimized': to,
            'unsynced_count': len(unsynced),
            'unsynced': unsynced[:20],
        }
