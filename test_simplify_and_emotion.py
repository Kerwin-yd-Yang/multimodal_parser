"""
测试观点精简和情绪标准化功能
"""
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

# 切换到test环境使用测试key
os.environ["ENVIRONMENT"] = "test"

from utils.viewpoint_simplifier import ViewpointSimplifier, remove_subject_from_viewpoint
from utils.emotion_analyzer import SentienceAnalyzer

def test_remove_subject_from_viewpoint():
    """测试移除研究主体名称"""
    print("=" * 80)
    print("测试1: 移除研究主体名称")
    print("=" * 80)

    test_cases = [
        ("铜: 价格上涨", "铜"),
        ("铜价格上涨", "铜"),
        ("预计震荡偏强", "铜"),
        ("预计：震荡偏强", "铜"),
        ("预计，短时间内价格上涨", "铜"),
        ("预计, 短时间内价格下跌", "铜"),
        ("铝价震荡运行", "铝"),
    ]

    for viewpoint, subject in test_cases:
        result = remove_subject_from_viewpoint(viewpoint, subject)
        print(f"  原始: {viewpoint}")
        print(f"  主体: {subject}")
        print(f"  结果: {result}")
        print()


def test_viewpoint_simplifier():
    """测试观点精简器"""
    print("=" * 80)
    print("测试2: 观点精简")
    print("=" * 80)

    test_cases = [
        ("预计下周连粕M01震荡偏强，国内现货一口价重心上移，基差继续负值承压。", "豆粕"),
        ("本周现货市场整体表现平稳，预计下周价格将继续维持震荡偏强走势，建议投资者关注持仓变化。", "铜"),
        ("受供应紧张影响，短期价格偏强运行，操作上建议逢低买入为主，注意风险控制。", "铜"),
        ("预计下周白羽肉鸡价格稳中偏弱运行。", "白羽肉鸡"),
        ("豆粕市场本周震荡偏强运行，受供应端支撑和需求端改善影响。", "豆粕"),
    ]

    simplifier = ViewpointSimplifier()

    for viewpoint, subject in test_cases:
        result = simplifier.simplify(viewpoint, subject)

        print(f"研究主体: {subject}")
        print(f"原始观点: {viewpoint}")
        print(f"精简结果: {result.simplified if result.success else result.error}")
        print(f"状态: {'成功' if result.success else '失败'}")
        print()


def test_emotion_analyzer():
    """测试情绪分析器"""
    print("=" * 80)
    print("测试3: 情绪分析器")
    print("=" * 80)

    # 测试情绪提取
    test_texts = [
        "价格上涨趋势明显",
        "价格走强，偏强运行",
        "震荡偏弱运行",
        "持稳运行，稳定",
        "下跌风险较大",
        "预计继续下行",
        "上行通道开启",
        "偏空",
        "短期走弱",
    ]

    print("=== 情绪提取测试 ===")
    for text in test_texts:
        emotion = SentienceAnalyzer.extract_emotion(text)
        print(f"  '{text}' -> {emotion}")
    print()

    # 测试情绪标准化
    test_emotions = [
        "上涨",
        "走强",
        "震荡偏强",
        "下跌",
        "走弱",
        "震荡偏弱",
        "震荡",
        "稳定",
        "1上涨",
        "2下跌",
        "UP",
        "DOWN",
        "看涨",
        "中性",
    ]

    print("=== 情绪标准化测试 ===")
    for emotion in test_emotions:
        normalized = SentienceAnalyzer.normalize_emotion(emotion)
        english = SentienceAnalyzer.map_to_output_code(normalized)
        number = SentienceAnalyzer.map_to_output_code_number(normalized)
        print(f"  '{emotion}' -> 标准化: {normalized}, 英文: {english}, 数字: {number}")
    print()

    # 测试情绪 strip
    test_strip = ["4震荡偏强", "5震荡偏弱", "1上涨", "3震荡运行"]
    print("=== 情绪数字去除测试 ===")
    for emotion in test_strip:
        stripped = SentienceAnalyzer.strip_emotion_number(emotion)
        print(f"  '{emotion}' -> {stripped}")
    print()

    # 测试完整映射
    print("=== 完整映射测试 ===")
    for emotion in test_emotions:
        normalized, mapped = SentienceAnalyzer.normalize_and_map(emotion, "english")
        print(f"  '{emotion}' -> 标准化: {normalized}, 映射: {mapped}")
    print()


def test_complete_workflow():
    """测试完整工作流"""
    print("=" * 80)
    print("测试4: 完整工作流（情绪标准化+观点精简）")
    print("=" * 80)

    test_viewpoints = [
        {"研究主体": "铜", "主体观点": "预计下周铜价将继续维持震荡偏强走势，建议投资者关注持仓变化", "品种情绪": "震荡偏强"},
        {"研究主体": "豆粕", "主体观点": "预计下周连粕M01震荡偏强，国内现货一口价重心上移", "品种情绪": "偏强"},
        {"研究主体": "铝", "主体观点": "铝价本周震荡运行，受供应恢复影响价格承压", "品种情绪": "走弱"},
        {"研究主体": "原油", "主体观点": "原油价格本周震荡上涨，受地缘政治风险影响", "品种情绪": "上涨"},
    ]

    print("原始观点:")
    for i, vp in enumerate(test_viewpoints, 1):
        print(f"  {i}. {vp['研究主体']}: {vp['主体观点'][:40]}... (情绪: {vp['品种情绪']})")
    print()

    # 情绪标准化
    print("=== 情绪标准化 ===")
    for vp in test_viewpoints:
        original = vp.get("品种情绪", "")
        if original:
            normalized = SentienceAnalyzer.normalize_emotion(original)
            english = SentienceAnalyzer.map_to_output_code(normalized)
            number = SentienceAnalyzer.map_to_output_code_number(normalized)

            vp["品种情绪_原始"] = original
            vp["品种情绪"] = normalized
            vp["品种情绪_英文"] = english
            vp["品种情绪_数字"] = number

            print(f"  {vp['研究主体']}: {original} -> {normalized} (英文: {english}, 数字: {number})")
    print()

    # 观点精简
    print("=== 观点精简 ===")
    simplifier = ViewpointSimplifier()

    for vp in test_viewpoints:
        original = vp.get("主体观点", "")
        if original:
            result = simplifier.simplify(original, vp["研究主体"])

            if result.success:
                vp["主体观点_原始"] = original
                vp["主体观点"] = result.simplified

                print(f"  {vp['研究主体']}: {original[:40]}... -> {result.simplified}")
            else:
                print(f"  {vp['研究主体']}: 精简失败 - {result.error}")
    print()

    print("最终结果:")
    print()
    for i, vp in enumerate(test_viewpoints, 1):
        print(f"{i}. {vp['研究主体']}")
        print(f"   观点: {vp.get('主体观点', '')}")
        print(f"   情绪: {vp.get('品种情绪', '')} (英文: {vp.get('品种情绪_英文', '')}, 数字: {vp.get('品种情绪_数字', '')})")
        print()


if __name__ == "__main__":
    test_remove_subject_from_viewpoint()
    test_viewpoint_simplifier()
    test_emotion_analyzer()
    test_complete_workflow()

    print("=" * 80)
    print("测试完成！")
    print("=" * 80)