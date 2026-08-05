"""
观点后处理器

复刻自生产环境的后处理逻辑，包括：
1. 过滤无效主体
2. 过滤全英文观点
3. 拆分复合主体（如"铜/铝"）
4. 品种名称统一
5. 品种去重
6. tag_id匹配
7. 情绪标准化
"""
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

import sys
from pathlib import Path as CorePath
sys.path.insert(0, str(CorePath(__file__).parent.parent))

from parsers.core.logger import get_logger

logger = get_logger("post_processor")


# ===== 常量配置 =====

# 研究主体过滤列表
SUBJECT_FILTER_LIST = [
    "分割品",
    "黑色",
    "能化",
    "市场毛鸭",
]

# 特殊品种映射（研究主体 → 用于匹配的品种名）
SPECIAL_VARIETY_MAPPING = {
    "股指": "股票",
    "铝锭": "电解铝",
    "沪镍": "镍",
    "有色": "有色金属",
}

# 研究主体映射表（简称 -> 全称）
SUBJECT_MAPPING = {
    "PVC": "聚氯乙烯",
    "L": "聚乙烯",
    "PP": "聚丙烯",
    "PX": "对二甲苯",
    "PTA": "精对苯二甲酸",
    "P": "棕榈油",
    "BU2602": "沥青",
    "FU2603": "燃料油",
    "LU2603": "低硫燃料油",
    "SC2604": "原油",
    "LPG": "液化石油气",
    "LLDPE": "聚乙烯",
    "鲜苹果": "苹果",
    "集运欧线": "集运指数（欧线）",
    # 扩展映射（基于生产环境）
    "C": "玉米",
    "CS": "玉米淀粉",
    "A": "豆一",
    "M": "豆粕",
    "Y": "豆油",
    "P": "棕榈油",
    "OI": "菜籽油",
    "RM": "菜籽粕",
    "JD": "鸡蛋",
    "LH": "生猪",
    "PG": "液化石油气",
    "EB": "苯乙烯",
    "EG": "乙二醇",
    "TA": "PTA",
    "MA": "甲醇",
    "SA": "纯碱",
    "FG": "玻璃",
    "UR": "尿素",
    "SR": "白糖",
    "CF": "棉花",
    "PK": "花生",
    "AP": "苹果",
    "CY": "棉纱",
    "CJ": "红枣",
    "SF": "硅铁",
    "SM": "锰硅",
    "ZC": "动力煤",
    "JM": "焦煤",
    "J": "焦炭",
    "I": "铁矿石",
    "RB": "螺纹钢",
    "HC": "热卷",
    "SS": "不锈钢",
    "NI": "镍",
    "CU": "铜",
    "AL": "铝",
    "ZN": "锌",
    "PB": "铅",
    "SN": "锡",
    "AU": "黄金",
    "AG": "白银",
    "RU": "天然橡胶",
    "NR": "20号胶",
    "BU": "沥青",
    "FU": "燃料油",
    "LU": "低硫燃料油",
    "SC": "原油",
    "SP": "纸浆",
}

# 反向映射表（全称 -> 简称），用于tag匹配
SUBJECT_MAPPING_REVERSE = {v: k for k, v in SUBJECT_MAPPING.items()}


@dataclass
class TagMatchResult:
    """标签匹配结果"""
    tag_id: Optional[str] = None
    name_root: Optional[str] = None


@dataclass
class DedupResult:
    """消歧结果"""
    original_name: str
    unified_name: str
    tag_id: Optional[str] = None
    name_root: Optional[str] = None
    is_matched: bool = True


@dataclass
class PostProcessResult:
    """后处理结果"""
    # ===== 无默认值字段（必须在前面） =====
    success: bool
    viewpoints: List[Dict[str, Any]]

    # ===== 有默认值字段（必须在后面） =====
    filtered_count: int = 0
    split_count: int = 0
    unified_count: int = 0
    dedup_count: int = 0
    normalized_count: int = 0
    error: Optional[str] = None


class EnglishDetector:
    """英文检测工具"""

    @staticmethod
    def is_all_english(text: str) -> bool:
        """
        判断文本是否全英文

        Args:
            text: 文本内容

        Returns:
            是否全英文
        """
        if not text:
            return False

        # 使用正则表达式匹配中文字符范围
        return not re.search(r'[一-龥]', text)

    @staticmethod
    def count_chinese_chars(text: str) -> int:
        """
        统计中文字符数量

        Args:
            text: 文本内容

        Returns:
            中文字符数量
        """
        if not text:
            return 0

        return len(re.findall(r'[一-龥]', text))


class VarietyNameParser:
    """品种名称解析和统一工具"""

    @staticmethod
    def extract_core_name(variety_name: str) -> str:
        """
        从品种名称中提取核心品种名称

        Args:
            variety_name: 品种名称

        Returns:
            核心品种名称
        """
        if not variety_name:
            return ""

        # 去除年份（4位数字）
        name = re.sub(r'\d{4}', '', variety_name)

        # 去除交易所前缀（中文和英文）
        prefixes = [
            '沪', '深', 'SHFE', 'DCE', 'ZCE', 'INE', 'CBOT', 'LME',
            '郑', '大连', '上海', '纽约', '伦敦', '大商所', '郑商所', '上期所',
            '中金所', '广期所', '能源中心'
        ]
        for prefix in prefixes:
            if name.startswith(prefix):
                name = name[len(prefix):]
                break

        # 去除分隔符
        name = name.replace('-', '').replace('_', '').strip()

        return name

    @staticmethod
    def normalize_variety_name(name: str) -> str:
        """
        规范化品种名称（基于映射表）

        Args:
            name: 品种名称

        Returns:
            规范化后的名称
        """
        if name in SUBJECT_MAPPING:
            return SUBJECT_MAPPING[name]

        return name

    @staticmethod
    def unify_variety_name(name: str) -> str:
        """
        完整的品种名称统一流程

        Args:
            name: 原始品种名称

        Returns:
            统一后的品种名称
        """
        if not name:
            return name

        # 1. 特殊品种映射
        if name in SPECIAL_VARIETY_MAPPING:
            return SPECIAL_VARIETY_MAPPING[name]

        # 2. 提取核心名称（去除年份、交易所前缀等）
        core_name = VarietyNameParser.extract_core_name(name)
        if not core_name:
            return name

        # 3. 使用映射表规范化
        unified = VarietyNameParser.normalize_variety_name(core_name)

        # 4. 如果核心名称为空或与原名称相同，则直接返回原名称
        if not unified:
            unified = name

        return unified


class TagMatcher:
    """标签匹配器"""

    def __init__(self, dict_path: Optional[str] = None):
        """
        初始化标签匹配器

        Args:
            dict_path: name2tag字典路径，如果为None则使用默认路径
        """
        self._name2tag_dict: Optional[Dict[str, Any]] = None
        self._dict_path = dict_path

    def _get_name2tag_dict(self) -> Dict[str, Any]:
        """获取name2tag字典"""
        if self._name2tag_dict is None:
            dict_path = self._dict_path

            if dict_path is None:
                # 尝试多个可能的路径
                possible_paths = [
                    Path("data/name2tag_dict.json"),
                    Path("name2tag_dict.json"),
                ]

                dict_path = None
                for path in possible_paths:
                    if path.exists():
                        dict_path = path
                        logger.debug(f"找到 name2tag_dict.json: {path}")
                        break

                if dict_path is None:
                    logger.warning(f"未找到 name2tag_dict.json 文件")
                    self._name2tag_dict = {}
                    return self._name2tag_dict

            try:
                with open(dict_path, "r", encoding="utf-8") as f:
                    self._name2tag_dict = json.load(f)
                logger.debug(f"加载了 {len(self._name2tag_dict)} 个品种的tag映射")
            except Exception as e:
                logger.warning(f"加载 name2tag_dict.json 失败: {e}")
                self._name2tag_dict = {}

        return self._name2tag_dict

    @staticmethod
    def _pick_best_root(roots: list) -> Optional[Dict[str, str]]:
        """
        从roots中按优先级选择最佳匹配：
        1. 优先选 name_root 以 "品种>" 开头的
        2. 其次选 name_root 以 "市场>期货>" 开头的
        3. 都没匹配到返回 None
        """
        if not roots:
            return None

        for root in roots:
            if root.get("name_root", "").startswith("品种>"):
                return root

        for root in roots:
            if root.get("name_root", "").startswith("市场>期货>"):
                return root

        return None

    def match_tag(self, variety_name: str) -> TagMatchResult:
        """
        匹配品种名称对应的tag_id和name_root

        Args:
            variety_name: 品种名称

        Returns:
            TagMatchResult包含tag_id和name_root
        """
        name2tag = self._get_name2tag_dict()

        result = TagMatchResult()

        if not name2tag:
            return result

        # 0. 特殊品种映射：优先处理特殊映射关系
        if variety_name in SPECIAL_VARIETY_MAPPING:
            mapped_name = SPECIAL_VARIETY_MAPPING[variety_name]
            if mapped_name in name2tag:
                best = self._pick_best_root(name2tag[mapped_name].get("root", []))
                if best:
                    result.tag_id = best.get("tag_root")
                    result.name_root = best.get("name_root")
                    logger.debug(f"使用特殊品种映射匹配: {variety_name} -> {mapped_name}")
                    return result

        # 1. 字典直接查找
        if variety_name in name2tag:
            best = self._pick_best_root(name2tag[variety_name].get("root", []))
            if best:
                result.tag_id = best.get("tag_root")
                result.name_root = best.get("name_root")
                return result

        # 2. 映射表匹配：全称（如"聚氯乙烯"）→ 简称（如"PVC"）
        if variety_name in SUBJECT_MAPPING_REVERSE:
            mapped_name = SUBJECT_MAPPING_REVERSE[variety_name]
            if mapped_name in name2tag:
                best = self._pick_best_root(name2tag[mapped_name].get("root", []))
                if best:
                    result.tag_id = best.get("tag_root")
                    result.name_root = best.get("name_root")
                    logger.debug(f"使用映射表匹配: {variety_name} -> {mapped_name}")
                    return result

        # 3. 路径末节点匹配：遍历字典，检查name_root的最后一个节点
        for dict_name in name2tag:
            best = self._pick_best_root(name2tag[dict_name].get("root", []))
            if best:
                name_root = best.get("name_root", "")
                name_parts = name_root.split('>')
                if name_parts and name_parts[-1] == variety_name:
                    result.tag_id = best.get("tag_root")
                    result.name_root = name_root
                    logger.debug(f"使用路径末节点匹配: {variety_name} -> {name_root}")
                    return result

        return result


class VarietyUnifier:
    """品种统一器"""

    def __init__(self, tag_matcher: Optional[TagMatcher] = None):
        """
        初始化品种统一器

        Args:
            tag_matcher: 标签匹配器
        """
        self.tag_matcher = tag_matcher or TagMatcher()

    def unify(self, variety_name: str) -> DedupResult:
        """
        统一品种名称并匹配tag_id

        Args:
            variety_name: 原始品种名称

        Returns:
            消歧结果
        """
        original_name = variety_name

        if not original_name:
            return DedupResult(
                original_name=original_name,
                unified_name=original_name,
                is_matched=False
            )

        # 1. 使用品种名称解析器进行统一
        unified_name = VarietyNameParser.unify_variety_name(original_name)

        # 2. 如果统一后名称与原名称不同，记录日志
        if unified_name != original_name:
            logger.debug(f"品种名称统一: {original_name} -> {unified_name}")

        # 3. 匹配tag_id
        tag_result = self.tag_matcher.match_tag(unified_name)

        return DedupResult(
            original_name=original_name,
            unified_name=unified_name,
            tag_id=tag_result.tag_id,
            name_root=tag_result.name_root,
            is_matched=tag_result.tag_id is not None
        )


class PostProcessor:
    """后处理器"""

    def __init__(self, tag_matcher: Optional[TagMatcher] = None):
        """
        初始化后处理器

        Args:
            tag_matcher: 标签匹配器，如果为None则创建新实例
        """
        self.tag_matcher = tag_matcher or TagMatcher()
        self.variety_unifier = VarietyUnifier(self.tag_matcher)

    @classmethod
    def should_filter_subject(cls, subject: str) -> bool:
        """
        判断研究主体是否在过滤列表中

        Args:
            subject: 研究主体

        Returns:
            是否应该过滤
        """
        return subject in SUBJECT_FILTER_LIST

    @classmethod
    def should_filter_all_english_view(cls, view_text: str) -> bool:
        """
        判断主体观点是否全英文

        Args:
            view_text: 主体观点文本

        Returns:
            是否应该过滤
        """
        return EnglishDetector.is_all_english(view_text)

    @staticmethod
    def split_compound_subject(subject: str, view_text: str = "", emotion: str = "") -> List[Dict[str, str]]:
        """
        拆分复合研究主体（如"铜/铝"）

        Args:
            subject: 研究主体
            view_text: 主体观点
            emotion: 品种情绪

        Returns:
            拆分后的观点列表
        """
        # 如果研究主体包含"/"，进行拆分
        if "/" not in subject:
            return [{
                "研究主体": subject,
                "主体观点": view_text,
                "品种情绪": emotion
            }]

        # 按"/"拆分研究主体
        sub_subjects = [s.strip() for s in subject.split("/") if s.strip()]

        # 为每个子主体创建独立的观点记录（使用相同的观点文本）
        results = []
        for sub_subject in sub_subjects:
            results.append({
                "研究主体": sub_subject,
                "主体观点": view_text,
                "品种情绪": emotion
            })

        logger.debug(f"拆分复合研究主体: {subject} -> {sub_subjects}")
        return results

    @classmethod
    def deduplicate_by_subject(cls, records: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        按研究主体去重，保留主体观点较长的记录

        Args:
            records: 记录列表

        Returns:
            去重后的记录列表
        """
        subject_groups = {}

        for record in records:
            subject = record.get("研究主体", "")
            if subject not in subject_groups:
                subject_groups[subject] = []
            subject_groups[subject].append(record)

        deduped = []
        for subject, group in subject_groups.items():
            if len(group) == 1:
                deduped.append(group[0])
            else:
                sorted_group = sorted(
                    group,
                    key=lambda x: len(x.get("主体观点", "")),
                    reverse=True
                )
                kept = sorted_group[0]
                removed_count = len(group) - 1

                if removed_count > 0:
                    logger.debug(f"去重：主体'{subject}'保留内容较长的记录，移除 {removed_count} 条")

                deduped.append(kept)

        return deduped

    @staticmethod
    def _subject_match(subject: str, allowed: str) -> bool:
        """
        判断两个研究主体名称是否匹配（用于模糊匹配）

        Args:
            subject: 提取的研究主体名称
            allowed: 允许的研究主体名称

        Returns:
            是否匹配
        """
        if not subject or not allowed:
            return False

        # 去除常见的前缀后缀
        clean_subject = subject.replace('沪', '').replace('期货', '').replace('主力', '').strip()
        clean_allowed = allowed.replace('沪', '').replace('期货', '').replace('主力', '').strip()

        # 检查是否包含核心词
        if clean_subject in clean_allowed or clean_allowed in clean_subject:
            return True

        return False

    def process_viewpoints(
        self,
        viewpoints: List[Dict[str, str]],
        enable_filter: bool = True,
        enable_split: bool = True,
        enable_unify: bool = True,
        enable_dedup: bool = True,
        enable_tag_match: bool = True,
        enable_emotion_normalize: bool = True
    ) -> PostProcessResult:
        """
        完整的后处理流程

        Args:
            viewpoints: 原始观点列表
            enable_filter: 是否启用过滤
            enable_split: 是否启用拆分
            enable_unify: 是否启用品种名称统一
            enable_dedup: 是否启用去重
            enable_tag_match: 是否启用标签匹配
            enable_emotion_normalize: 是否启用情绪标准化

        Returns:
            后处理结果
        """
        if not viewpoints:
            return PostProcessResult(
                success=True,
                viewpoints=[],
                filtered_count=0,
                split_count=0,
                dedup_count=0,
                unified_count=0
            )

        logger.debug(f"开始后处理，原始观点数量: {len(viewpoints)}")

        processed = viewpoints.copy()
        filtered_count = 0
        split_count = 0
        unified_count = 0
        dedup_count = 0

        # ===== 步骤1: 过滤无效观点 =====
        if enable_filter:
            logger.debug("[步骤1] 过滤无效观点...")
            filtered = []
            for vp in processed:
                subject = vp.get("研究主体", "")
                view_text = vp.get("主体观点", "")

                # 过滤条件
                should_filter = False

                # 条件1: 研究主体在过滤列表中
                if self.should_filter_subject(subject):
                    logger.debug(f"  过滤(无效主体): {subject}")
                    should_filter = True

                # 条件2: 主体观点全英文
                elif view_text and self.should_filter_all_english_view(view_text):
                    logger.debug(f"  过滤(全英文): {subject}")
                    should_filter = True

                if not should_filter:
                    filtered.append(vp)
                else:
                    filtered_count += 1

            processed = filtered
            logger.debug(f"  过滤后: {len(processed)}个观点，移除{filtered_count}个")

        # ===== 步骤2: 拆分复合主体 =====
        if enable_split:
            logger.debug("[步骤2] 拆分复合主体...")
            split_results = []
            for vp in processed:
                subject = vp.get("研究主体", "")
                view_text = vp.get("主体观点", "")
                emotion = vp.get("品种情绪", "")

                if "/" in subject:
                    split_entries = self.split_compound_subject(subject, view_text, emotion)
                    split_results.extend(split_entries)
                    split_count += (len(split_entries) - 1)
                else:
                    split_results.append(vp)

            processed = split_results
            logger.debug(f"  拆分后: {len(processed)}个观点，新增{split_count}个")

        # ===== 步骤3: 品种名称统一 =====
        if enable_unify:
            logger.debug("[步骤3] 品种名称统一...")
            for vp in processed:
                original_name = vp.get("研究主体", "")
                if not original_name:
                    continue

                # 使用统一器进行品种名称统一
                dedup_result = self.variety_unifier.unify(original_name)

                # 更新研究主体
                vp["研究主体"] = dedup_result.unified_name
                vp["研究主体_原始"] = original_name

                # 如果名称发生变化，增加计数
                if dedup_result.unified_name != original_name:
                    unified_count += 1
                    logger.debug(f"  名称统一: {original_name} -> {dedup_result.unified_name}")

            logger.debug(f"  统一名称数量: {unified_count}个")

        # ===== 步骤4: 品种去重 =====
        if enable_dedup:
            logger.debug("[步骤4] 品种去重...")
            original_count = len(processed)
            processed = self.deduplicate_by_subject(processed)
            dedup_count = original_count - len(processed)
            logger.debug(f"  去重后: {len(processed)}个观点，移除{dedup_count}个重复主体")

        # ===== 步骤5: 匹配tag_id =====
        if enable_tag_match:
            logger.debug("[步骤5] 匹配tag_id...")
            matched_count = 0
            for vp in processed:
                subject = vp.get("研究主体", "")
                tag_result = self.tag_matcher.match_tag(subject)

                vp["tag_id"] = tag_result.tag_id
                vp["name_root"] = tag_result.name_root

                if tag_result.tag_id:
                    matched_count += 1
                    logger.debug(f"  {subject} -> tag_id: {tag_result.tag_id}")
                else:
                    logger.debug(f"  {subject} -> 未匹配到tag_id")

            logger.debug(f"  tag_id匹配数量: {matched_count}/{len(processed)}个")

        # ===== 步骤6: 情绪标准化 =====
        if enable_emotion_normalize:
            logger.debug("[步骤6] 情绪标准化...")
            from .emotion_analyzer import SentienceAnalyzer

            normalized_count = 0
            for vp in processed:
                original_emotion = vp.get("品种情绪", "")
                if original_emotion:
                    # 规范化情绪
                    normalized = SentienceAnalyzer.normalize_emotion(original_emotion)
                    vp["品种情绪_原始"] = original_emotion
                    vp["品种情绪"] = normalized

                    # 添加英文代码
                    english_code = SentienceAnalyzer.map_to_output_code(normalized)
                    number_code = SentienceAnalyzer.map_to_output_code_number(normalized)

                    vp["品种情绪_英文"] = english_code
                    vp["品种情绪_数字"] = number_code

                    if normalized != original_emotion:
                        normalized_count += 1
                        logger.debug(f"  情绪标准化: {original_emotion} -> {normalized}")

            logger.debug(f"  情绪标准化数量: {normalized_count}个")

        logger.debug(f"后处理完成: 过滤{filtered_count} 拆分{split_count} 统一{unified_count} 情绪{normalized_count} 去重{dedup_count} -> 最终{len(processed)}个观点")

        return PostProcessResult(
            success=True,
            viewpoints=processed,
            filtered_count=filtered_count,
            split_count=split_count,
            dedup_count=dedup_count,
            unified_count=unified_count,
            normalized_count=normalized_count
        )


# 便捷函数
def process_viewpoints(
    viewpoints: List[Dict[str, str]],
    dict_path: Optional[str] = None,
    enable_filter: bool = True,
    enable_split: bool = True,
    enable_unify: bool = True,
    enable_dedup: bool = True,
    enable_tag_match: bool = True,
    enable_emotion_normalize: bool = True
) -> PostProcessResult:
    """
    便捷函数：处理观点列表

    Args:
        viewpoints: 原始观点列表
        dict_path: name2tag字典路径
        enable_filter: 是否启用过滤
        enable_split: 是否启用拆分
        enable_unify: 是否启用品种名称统一
        enable_dedup: 是否启用去重
        enable_tag_match: 是否启用标签匹配
        enable_emotion_normalize: 是否启用情绪标准化

    Returns:
        后处理结果
    """
    tag_matcher = TagMatcher(dict_path) if dict_path else TagMatcher()
    processor = PostProcessor(tag_matcher)
    return processor.process_viewpoints(
        viewpoints,
        enable_filter=enable_filter,
        enable_split=enable_split,
        enable_unify=enable_unify,
        enable_dedup=enable_dedup,
        enable_tag_match=enable_tag_match
    )
