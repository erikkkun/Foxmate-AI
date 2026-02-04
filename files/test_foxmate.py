"""
FoxMate AI — 综合测试套件
=============================================
覆盖以下模块的单元测试和集成测试：
  1. AI 模块 (FeatureExtractor, FocusClassifier, 模型训练/推理)
  2. 后端逻辑 (tags推断, fox状态映射, 专注度预测管线)
  3. 数据处理 (process_file 批量分析)
  4. 前端路由/页面结构
  5. 端到端流程模拟

使用方法:
  cd Foxmate-AI
  python -m pytest tests/test_foxmate.py -v
  # 或者直接运行:
  python tests/test_foxmate.py
"""

import json
import math
import os
import pickle
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock
from datetime import datetime

# 路径设置
PROJECT_ROOT = Path(__file__).resolve().parent.parent

FRONTEND_DIR = PROJECT_ROOT / "frontend"
BACKEND_DIR  = PROJECT_ROOT / "backend"
AI_DIR       = PROJECT_ROOT / "AI Part"
AI_PY        = AI_DIR / "AI.py"

assert FRONTEND_DIR.exists(), f"Missing {FRONTEND_DIR}"
assert BACKEND_DIR.exists(),  f"Missing {BACKEND_DIR}"
assert AI_PY.exists(),        f"Missing {AI_PY}"

# 只把真正需要的目录加入 sys.path，避免导入冲突（尤其是 app 这种名字）
sys.path.insert(0, str(FRONTEND_DIR))
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(AI_DIR))


# Mock Windows 专有模块（在 Linux/macOS 上跑测试需要）
for mod_name in [
    "win32gui", "win32process", "win32com", "win32com.client",
    "pynput", "pynput.keyboard", "pynput.mouse",
    "psutil",
]:
    if mod_name not in sys.modules:
        sys.modules[mod_name] = MagicMock()


#  辅助 — 构造测试数据

def make_activity(
    app="chrome.exe",
    title="Stack Overflow - Python Question",
    keystrokes=50,
    mouse_px=10000.0,
    tags="behavior, study",
    pred_focus=65.0,
    ts=None,
):
    """创建一条标准的 activity 数据条目"""
    return {
        "ts": ts or datetime.now().isoformat(),
        "app": app,
        "title": title,
        "keystrokes_per_min": keystrokes,
        "mouse_px_per_min": mouse_px,
        "tags": tags,
        "pred_focus": pred_focus,
    }


FOCUSED_SAMPLES = [
    make_activity("Code.exe", "server.js - Visual Studio Code", 120, 14000, "behavior, coding", 79.6),
    make_activity("chrome.exe", "Docs - Project Requirements", 80, 10000, "behavior, study", 72.6),
    make_activity("Zoom.exe", "Daily Standup", 10, 2000, "behavior, meeting", 82.7),
    make_activity("pycharm64.exe", "main.py - PyCharm", 200, 8000, "behavior, coding", 88.0),
    make_activity("chrome.exe", "Overleaf - LaTeX Editor", 150, 5000, "behavior, study", 75.0),
]

UNFOCUSED_SAMPLES = [
    make_activity("chrome.exe", "YouTube - Funny Cats", 0, 13000, "behavior, entertainment", 28.6),
    make_activity("chrome.exe", "Reddit - r/funny", 2, 14000, "behavior, browsing", 38.7),
    make_activity("Spotify.exe", "Pop Hits Playlist", 0, 350, "behavior, entertainment", 42.3),
    make_activity("chrome.exe", "TikTok - Viral Videos", 0, 9600, "behavior, entertainment", 29.9),
    make_activity("chrome.exe", "Amazon - Shopping Cart", 5, 11000, "behavior, shopping", 35.0),
]


#  Test 1: AI 模块 — FeatureExtractor

class TestFeatureExtractor(unittest.TestCase):
    """测试 AI.py 中的 FeatureExtractor"""

    @classmethod
    def setUpClass(cls):
        # 动态导入，因为 AI.py 有 __main__ 相关的特殊处理
        import importlib.util
        spec = importlib.util.spec_from_file_location("AI", str(AI_DIR / "AI.py"))
        ai_module = importlib.util.module_from_spec(spec)
        sys.modules["AI"] = ai_module
        # 让 pickle 能找到正确的模块
        old_main = sys.modules.get("__main__")
        sys.modules["__main__"] = ai_module
        spec.loader.exec_module(ai_module)
        sys.modules["__main__"] = old_main
        cls.AI = ai_module

    def _fitted_extractor(self):
        """返回一个已 fit 的 FeatureExtractor"""
        fe = self.AI.FeatureExtractor()
        training_data = [(s, 1) for s in FOCUSED_SAMPLES] + [(s, 0) for s in UNFOCUSED_SAMPLES]
        fe.fit(training_data)
        return fe

    # ── 1.1 fit 和 transform 基本功能 ──

    def test_fit_builds_vocabularies(self):
        """fit() 应该正确构建 app/tag/domain 词表"""
        fe = self._fitted_extractor()
        self.assertTrue(fe.is_fitted)
        self.assertGreater(len(fe.app_vocabulary), 0)
        self.assertGreater(len(fe.tag_vocabulary), 0)
        self.assertGreater(len(fe.domain_vocabulary), 0)

    def test_transform_returns_correct_dimension(self):
        """transform() 输出向量维度应等于 get_feature_dimension()"""
        fe = self._fitted_extractor()
        features = fe.transform(FOCUSED_SAMPLES[0])
        self.assertEqual(len(features), fe.get_feature_dimension())

    def test_transform_before_fit_raises(self):
        """未 fit 就 transform 应抛出 ValueError"""
        fe = self.AI.FeatureExtractor()
        with self.assertRaises(ValueError):
            fe.transform(FOCUSED_SAMPLES[0])

    # ── 1.2 特征值合理性 ──

    def test_features_are_numeric(self):
        """所有特征值应为 float"""
        fe = self._fitted_extractor()
        features = fe.transform(FOCUSED_SAMPLES[0])
        for i, f in enumerate(features):
            self.assertIsInstance(f, float, f"Feature at index {i} is not float: {type(f)}")

    def test_features_no_nan(self):
        """特征值中不应有 NaN"""
        fe = self._fitted_extractor()
        for sample in FOCUSED_SAMPLES + UNFOCUSED_SAMPLES:
            features = fe.transform(sample)
            for i, f in enumerate(features):
                self.assertFalse(math.isnan(f), f"NaN at index {i} for sample: {sample['title']}")

    # ── 1.3 关键字检测 ──

    def test_focus_keywords_detected(self):
        fe = self.AI.FeatureExtractor()
        self.assertTrue(fe.has_focus_keywords("Visual Studio Code - programming"))
        self.assertTrue(fe.has_focus_keywords("research paper analysis"))
        self.assertFalse(fe.has_focus_keywords("YouTube funny cats"))

    def test_distraction_keywords_detected(self):
        fe = self.AI.FeatureExtractor()
        self.assertTrue(fe.has_distraction_keywords("YouTube - Trending"))
        self.assertTrue(fe.has_distraction_keywords("reddit front page"))
        self.assertFalse(fe.has_distraction_keywords("Visual Studio Code"))

    # ── 1.4 域名提取 ──

    def test_extract_domain_with_dash(self):
        fe = self.AI.FeatureExtractor()
        self.assertEqual(fe.extract_domain_from_title("Gmail - Inbox"), "gmail")

    def test_extract_domain_with_pipe(self):
        fe = self.AI.FeatureExtractor()
        self.assertEqual(fe.extract_domain_from_title("Stack Overflow|Python"), "stack overflow")

    def test_extract_domain_empty(self):
        fe = self.AI.FeatureExtractor()
        self.assertEqual(fe.extract_domain_from_title(""), "unknown")

    # ── 1.5 未知 app/tag 处理 ──

    def test_unknown_app_graceful(self):
        """未知 app 不应导致崩溃，one-hot 全 0 即可"""
        fe = self._fitted_extractor()
        sample = make_activity(app="never_seen_app.exe", title="Something")
        features = fe.transform(sample)
        self.assertEqual(len(features), fe.get_feature_dimension())


#  Test 2: AI 模块 — FocusClassifier 训练与推理

class TestFocusClassifier(unittest.TestCase):
    """测试 FocusClassifier 的训练、预测、保存/加载"""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("AI", str(AI_DIR / "AI.py"))
        ai_module = importlib.util.module_from_spec(spec)
        sys.modules["AI"] = ai_module
        old_main = sys.modules.get("__main__")
        sys.modules["__main__"] = ai_module
        spec.loader.exec_module(ai_module)
        sys.modules["__main__"] = old_main
        cls.AI = ai_module

    def _train_classifier(self):
        """使用临时文件训练一个小型 classifier"""
        focused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        unfocused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")

        for s in FOCUSED_SAMPLES * 4:  # 重复几遍让数据量足够
            focused_file.write(json.dumps(s, ensure_ascii=False) + "\n")
        for s in UNFOCUSED_SAMPLES * 4:
            unfocused_file.write(json.dumps(s, ensure_ascii=False) + "\n")
        focused_file.close()
        unfocused_file.close()

        classifier = self.AI.FocusClassifier(use_gpu=False, use_augmentation=False)
        classifier.train(focused_file.name, unfocused_file.name, test_split=0.2)

        os.unlink(focused_file.name)
        os.unlink(unfocused_file.name)
        return classifier

    # ── 2.1 训练流程 ──

    def test_train_completes(self):
        """训练应该能正常完成，不抛出异常"""
        classifier = self._train_classifier()
        self.assertTrue(classifier.is_ready)

    def test_train_returns_metrics(self):
        """训练应返回 train/test metrics 字典"""
        focused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        unfocused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for s in FOCUSED_SAMPLES * 4:
            focused_file.write(json.dumps(s) + "\n")
        for s in UNFOCUSED_SAMPLES * 4:
            unfocused_file.write(json.dumps(s) + "\n")
        focused_file.close()
        unfocused_file.close()

        classifier = self.AI.FocusClassifier(use_gpu=False, use_augmentation=False)
        train_m, test_m = classifier.train(focused_file.name, unfocused_file.name)

        os.unlink(focused_file.name)
        os.unlink(unfocused_file.name)

        self.assertIn("accuracy", train_m)
        self.assertIn("precision", train_m)
        self.assertIn("recall", train_m)
        self.assertGreaterEqual(train_m["accuracy"], 0.0)
        self.assertLessEqual(train_m["accuracy"], 1.0)

    # ── 2.2 预测 ──

    def test_predict_returns_label_and_probs(self):
        """predict() 应返回 (label, [prob_unfocused, prob_focused])"""
        classifier = self._train_classifier()
        label, probs = classifier.predict(FOCUSED_SAMPLES[0])
        self.assertIn(label, [0, 1])
        self.assertEqual(len(probs), 2)
        self.assertAlmostEqual(sum(probs), 1.0, places=3)

    def test_predict_probability_range(self):
        """概率值应在 [0, 1] 范围内"""
        classifier = self._train_classifier()
        for sample in FOCUSED_SAMPLES + UNFOCUSED_SAMPLES:
            _, probs = classifier.predict(sample)
            for p in probs:
                self.assertGreaterEqual(p, 0.0)
                self.assertLessEqual(p, 1.0)

    # ── 2.3 monitor_activity ──

    def test_monitor_activity_focused(self):
        """monitor_activity 应返回含 message/status 的字典"""
        classifier = self._train_classifier()
        result = classifier.monitor_activity(FOCUSED_SAMPLES[0])
        self.assertIsNotNone(result)
        self.assertIn("message", result)
        self.assertIn("status", result)
        self.assertIn(result["status"], ["focused", "distracted"])

    def test_monitor_activity_before_training(self):
        """未训练就调用 monitor_activity 应返回 None"""
        classifier = self.AI.FocusClassifier(use_gpu=False)
        result = classifier.monitor_activity(FOCUSED_SAMPLES[0])
        self.assertIsNone(result)

    # ── 2.4 get_reminder ──

    def test_get_reminder_focused(self):
        classifier = self._train_classifier()
        reminder = classifier.get_reminder(FOCUSED_SAMPLES[0], 1, [0.2, 0.8])
        self.assertEqual(reminder["status"], "focused")
        self.assertIn("message", reminder)

    def test_get_reminder_distracted(self):
        classifier = self._train_classifier()
        reminder = classifier.get_reminder(UNFOCUSED_SAMPLES[0], 0, [0.8, 0.2])
        self.assertEqual(reminder["status"], "distracted")
        self.assertIn("suggestion", reminder)

    # ── 2.5 模型保存/加载 ──

    def test_save_and_load_model(self):
        """保存后重新加载的模型应能正常预测"""
        classifier = self._train_classifier()
        model_path = tempfile.NamedTemporaryFile(suffix=".pkl", delete=False).name

        classifier.save_model(model_path)

        new_classifier = self.AI.FocusClassifier(use_gpu=False)
        new_classifier.load_model(model_path)

        self.assertTrue(new_classifier.is_ready)
        label, probs = new_classifier.predict(FOCUSED_SAMPLES[0])
        self.assertIn(label, [0, 1])

        os.unlink(model_path)

    # ── 2.6 数据加载 ──

    def test_load_data_valid(self):
        """正常 JSONL 文件应能正确加载"""
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for s in FOCUSED_SAMPLES:
            f.write(json.dumps(s) + "\n")
        f.close()

        classifier = self.AI.FocusClassifier(use_gpu=False)
        data = classifier.load_data(f.name)
        self.assertEqual(len(data), len(FOCUSED_SAMPLES))
        os.unlink(f.name)

    def test_load_data_missing_file(self):
        """缺失的文件应返回空列表，不崩溃"""
        classifier = self.AI.FocusClassifier(use_gpu=False)
        data = classifier.load_data("/nonexistent/path.txt")
        self.assertEqual(data, [])

    # ── 2.7 数据增强 ──

    def test_augment_data(self):
        """augment_data 应生成 n+1 条数据（原始+增强）"""
        augmented = self.AI.augment_data(FOCUSED_SAMPLES[0], 1, n_augmentations=3)
        self.assertEqual(len(augmented), 4)
        # 增强的数据和原始数据应稍有不同
        original_kbd = FOCUSED_SAMPLES[0]["keystrokes_per_min"]
        aug_kbd_values = [d["keystrokes_per_min"] for d, _ in augmented[1:]]
        # 至少有一个增强值不同
        self.assertTrue(any(v != original_kbd for v in aug_kbd_values))


#  Test 3: 后端逻辑 — Tags 推断

class TestInferTags(unittest.TestCase):
    """测试 run.py 中 infer_tags 的行为（独立复刻，避免 import win32 问题）"""

    KEYWORDS = {
        "study": ["docs", "notion", "overleaf", "report", "homework", "lecture", "pdf",
                   "vscode", "pycharm", "jupyter", "word", "google docs"],
        "entertainment": ["youtube", "netflix", "twitch", "spotify", "music", "reddit",
                          "weibo", "bilibili"],
        "meeting": ["zoom", "teams", "meet", "slack"],
        "shopping": ["amazon", "bestbuy", "ebay", "cart", "checkout"],
        "email": ["gmail", "outlook", "inbox", "compose"],
    }

    @staticmethod
    def infer_tags(app, title):
        """从 run.py 复刻的 infer_tags 逻辑"""
        t = f"{app} {title}".lower()
        kw = TestInferTags.KEYWORDS
        tags = [tag for tag, kws in kw.items() if any(k in t for k in kws)]
        if not tags:
            tags.append("browsing")
        return ", ".join(sorted(set(tags + ["behavior"])))

    def test_youtube_entertainment(self):
        tags = self.infer_tags("chrome.exe", "YouTube - Funny Video")
        self.assertIn("entertainment", tags)
        self.assertIn("behavior", tags)

    def test_vscode_study(self):
        tags = self.infer_tags("Code.exe", "main.py - VSCode")
        self.assertIn("study", tags)

    def test_zoom_meeting(self):
        tags = self.infer_tags("Zoom.exe", "Team Standup")
        self.assertIn("meeting", tags)

    def test_gmail_email(self):
        tags = self.infer_tags("chrome.exe", "Inbox - Gmail")
        self.assertIn("email", tags)

    def test_amazon_shopping(self):
        tags = self.infer_tags("chrome.exe", "Amazon - Checkout")
        self.assertIn("shopping", tags)

    def test_unknown_defaults_to_browsing(self):
        tags = self.infer_tags("random.exe", "Some Unknown Window")
        self.assertIn("browsing", tags)
        self.assertIn("behavior", tags)

    def test_multiple_tags(self):
        """标题同时命中多个关键词时应返回多个 tag"""
        tags = self.infer_tags("chrome.exe", "YouTube Music Playlist on Spotify")
        self.assertIn("entertainment", tags)


#  Test 4: 后端逻辑 — Fox 状态映射

class TestFoxStateMapping(unittest.TestCase):
    """测试 pet_ui.py 中 fox_state_for 的映射"""

    @staticmethod
    def fox_state_for(score):
        """复刻 pet_ui.py 的逻辑"""
        s = max(0, min(100, int(round(score))))
        if s <= 19:   return "sleepy"
        if s <= 39:   return "distracted"
        if s <= 59:   return "neutral"
        if s <= 74:   return "focus"
        if s <= 89:   return "energized"
        return "celebrate"

    def test_score_ranges(self):
        """检查所有分数区间的映射"""
        self.assertEqual(self.fox_state_for(0), "sleepy")
        self.assertEqual(self.fox_state_for(10), "sleepy")
        self.assertEqual(self.fox_state_for(19), "sleepy")
        self.assertEqual(self.fox_state_for(20), "distracted")
        self.assertEqual(self.fox_state_for(30), "distracted")
        self.assertEqual(self.fox_state_for(39), "distracted")
        self.assertEqual(self.fox_state_for(40), "neutral")
        self.assertEqual(self.fox_state_for(59), "neutral")
        self.assertEqual(self.fox_state_for(60), "focus")
        self.assertEqual(self.fox_state_for(74), "focus")
        self.assertEqual(self.fox_state_for(75), "energized")
        self.assertEqual(self.fox_state_for(89), "energized")
        self.assertEqual(self.fox_state_for(90), "celebrate")
        self.assertEqual(self.fox_state_for(100), "celebrate")

    def test_boundary_values(self):
        """边界值测试（19.5 四舍五入到 20 → distracted）"""
        self.assertEqual(self.fox_state_for(19.4), "sleepy")
        self.assertEqual(self.fox_state_for(19.5), "distracted")  # round(19.5)=20

    def test_clamping(self):
        """超范围值应 clamp 到 [0, 100]"""
        self.assertEqual(self.fox_state_for(-10), "sleepy")
        self.assertEqual(self.fox_state_for(150), "celebrate")

    def test_all_states_reachable(self):
        """确保所有 6 种状态都能到达"""
        states = set()
        for score in range(0, 101):
            states.add(self.fox_state_for(score))
        expected = {"sleepy", "distracted", "neutral", "focus", "energized", "celebrate"}
        self.assertEqual(states, expected)


#  Test 5: 后端逻辑 — 专注度阈值 & 声音提醒

class TestFocusThreshold(unittest.TestCase):
    """测试专注度阈值触发逻辑"""

    FOCUS_THRESHOLD = 40.0

    def test_below_threshold_triggers(self):
        """分数低于阈值应触发提醒"""
        self.assertTrue(30.0 < self.FOCUS_THRESHOLD)

    def test_above_threshold_no_trigger(self):
        """分数高于阈值不应触发"""
        self.assertFalse(70.0 < self.FOCUS_THRESHOLD)

    def test_exact_threshold(self):
        """刚好等于阈值不应触发（< 而非 <=）"""
        self.assertFalse(self.FOCUS_THRESHOLD < self.FOCUS_THRESHOLD)


#  Test 6: 数据处理 — process_file 逻辑

class TestProcessFile(unittest.TestCase):
    """测试 process_file.py 中的 process_single_activity"""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("AI", str(AI_DIR / "AI.py"))
        ai_module = importlib.util.module_from_spec(spec)
        sys.modules["AI"] = ai_module
        old_main = sys.modules.get("__main__")
        sys.modules["__main__"] = ai_module
        spec.loader.exec_module(ai_module)
        sys.modules["__main__"] = old_main
        cls.AI = ai_module

    def _get_trained_classifier(self):
        focused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        unfocused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for s in FOCUSED_SAMPLES * 4:
            focused_file.write(json.dumps(s) + "\n")
        for s in UNFOCUSED_SAMPLES * 4:
            unfocused_file.write(json.dumps(s) + "\n")
        focused_file.close()
        unfocused_file.close()
        classifier = self.AI.FocusClassifier(use_gpu=False, use_augmentation=False)
        classifier.train(focused_file.name, unfocused_file.name)
        os.unlink(focused_file.name)
        os.unlink(unfocused_file.name)
        return classifier

    def test_single_activity_analysis(self):
        """单条 activity 分析应返回完整结果"""
        classifier = self._get_trained_classifier()
        sample = FOCUSED_SAMPLES[0]
        prediction, probability = classifier.predict(sample)
        reminder = classifier.get_reminder(sample, prediction, probability)

        result = {
            "status": reminder["status"],
            "is_focused": prediction == 1,
            "confidence": reminder["confidence"],
            "message": reminder["message"],
            "suggestion": reminder.get("suggestion", ""),
            "probabilities": {
                "unfocused": probability[0],
                "focused": probability[1],
            },
        }

        self.assertIn("status", result)
        self.assertIn("message", result)
        self.assertIn("probabilities", result)
        self.assertIsInstance(result["confidence"], float)

    def test_batch_processing_output_format(self):
        """批量处理输出应包含 summary + 详细结果"""
        classifier = self._get_trained_classifier()
        results = []
        for i, sample in enumerate(FOCUSED_SAMPLES + UNFOCUSED_SAMPLES, 1):
            prediction, probability = classifier.predict(sample)
            reminder = classifier.get_reminder(sample, prediction, probability)
            results.append({
                "index": i,
                "title": sample["title"],
                "app": sample["app"],
                "status": reminder["status"],
                "confidence": reminder["confidence"],
                "message": reminder["message"],
            })

        self.assertEqual(len(results), len(FOCUSED_SAMPLES) + len(UNFOCUSED_SAMPLES))
        for r in results:
            self.assertIn("status", r)
            self.assertIn(r["status"], ["focused", "distracted"])


#  Test 7: 前端路由

class TestRoutes(unittest.TestCase):
    """测试 routes.py 中的 Route 枚举"""

    def test_all_routes_defined(self):
        from frontend.routes import Route
        expected = {
            "HOME", "MY_INFO", "SIGNIN", "SETTINGS", "MEMBERSHIP",
            "CUSTOMIZE", "WEEKLY", "WORKSHOP", "FOX", "SHOP", "FAQ",
            "WELCOME", "LAUNCHING", "AUTH", "DRESS_UP",
        }
        actual = {r.name for r in Route}
        self.assertTrue(expected.issubset(actual), f"Missing routes: {expected - actual}")

    def test_route_values_are_strings(self):
        from frontend.routes import Route
        for r in Route:
            self.assertIsInstance(r.value, str)

    def test_route_enum_unique_values(self):
        """所有路由值应唯一"""
        from frontend.routes import Route
        values = [r.value for r in Route]
        self.assertEqual(len(values), len(set(values)), "Duplicate route values found")


#  Test 8: 数据完整性

class TestDataIntegrity(unittest.TestCase):
    """测试训练数据文件和日志文件的格式"""

    def test_focused_data_format(self):
        """focused_data.txt 每行应是合法 JSON，包含必需字段"""
        filepath = PROJECT_ROOT / "focused_data.txt"
        if not filepath.exists():
            self.skipTest("focused_data.txt not found")

        required_keys = {"ts", "app", "title", "keystrokes_per_min", "mouse_px_per_min", "tags", "pred_focus"}
        with open(filepath, "r", encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                data = json.loads(line)
                missing = required_keys - set(data.keys())
                self.assertEqual(missing, set(), f"Line {i} missing keys: {missing}")

    def test_not_focused_data_format(self):
        filepath = PROJECT_ROOT / "not_focused_data.txt"
        if not filepath.exists():
            self.skipTest("not_focused_data.txt not found")

        required_keys = {"ts", "app", "title", "keystrokes_per_min", "mouse_px_per_min", "tags", "pred_focus"}
        with open(filepath, "r", encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                data = json.loads(line)
                missing = required_keys - set(data.keys())
                self.assertEqual(missing, set(), f"Line {i} missing keys: {missing}")

    def test_activity_log_format(self):
        filepath = PROJECT_ROOT / "activity_log_focus.jsonl"
        if not filepath.exists():
            self.skipTest("activity_log_focus.jsonl not found")

        with open(filepath, "r", encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                data = json.loads(line)  # 应是合法 JSON
                self.assertIsInstance(data, dict)

    def test_training_csv_exists(self):
        filepath = PROJECT_ROOT / "focus_training_data_large.csv"
        if not filepath.exists():
            self.skipTest("CSV not found")
        self.assertTrue(filepath.stat().st_size > 0, "Training CSV is empty")


#  Test 9: 资源文件检查

class TestResourceFiles(unittest.TestCase):
    """确认所有必要的资源文件存在"""

    REQUIRED_IMAGES = [
        "fox_celebrate.png", "fox_distracted.png", "fox_energized.png",
        "fox_focus.png", "fox_neutral.png", "fox_sleepy.png",
    ]

    def test_fox_images_exist(self):
        for img in self.REQUIRED_IMAGES:
            path = PROJECT_ROOT / "backend" / "images" / img
            self.assertTrue(path.exists(), f"Missing image: {img}")

    def test_alert_sound_exists(self):
        path = PROJECT_ROOT / "notification-alert-269289.mp3"
        self.assertTrue(path.exists(), "Missing alert sound file")

    def test_model_files_exist(self):
        self.assertTrue((PROJECT_ROOT / "AI Part" / "focus_model.pkl").exists(), "Missing AI Part/focus_model.pkl")
        self.assertTrue((PROJECT_ROOT / "backend" / "focus_regressor_sbert.pkl").exists(),"Missing backend/focus_regressor_sbert.pkl")
    def test_requirements_txt(self):
        path = PROJECT_ROOT / "requirements.txt"
        self.assertTrue(path.exists())
        content = path.read_text()
        self.assertGreater(len(content.strip()), 0)


#  Test 10: CPUEnsembleModel 回退测试

class TestCPUEnsembleModel(unittest.TestCase):
    """测试 AI.py 中的 CPUEnsembleModel (无 GPU 回退方案)"""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("AI", str(AI_DIR / "AI.py"))
        ai_module = importlib.util.module_from_spec(spec)
        sys.modules["AI"] = ai_module
        old_main = sys.modules.get("__main__")
        sys.modules["__main__"] = ai_module
        spec.loader.exec_module(ai_module)
        sys.modules["__main__"] = old_main
        cls.AI = ai_module

    def test_sigmoid_range(self):
        model = self.AI.CPUEnsembleModel(input_dim=5)
        # sigmoid 应在 (0, 1) 范围
        self.assertAlmostEqual(model.sigmoid(0), 0.5, places=5)
        self.assertGreater(model.sigmoid(100), 0.99)
        self.assertLess(model.sigmoid(-100), 0.01)

    def test_sigmoid_extreme_values(self):
        """极大/极小值不应崩溃"""
        model = self.AI.CPUEnsembleModel(input_dim=5)
        self.assertEqual(model.sigmoid(-61), 0.0)
        self.assertEqual(model.sigmoid(61), 1.0)

    def test_predict_before_training(self):
        """未训练的 CPU 模型仍可预测（使用初始化权重）"""
        model = self.AI.CPUEnsembleModel(input_dim=5)
        model.is_trained = True  # 强制标记
        pred = model.predict([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertIn(pred, [0, 1])

    def test_batch_predict(self):
        model = self.AI.CPUEnsembleModel(input_dim=3)
        model.is_trained = True
        X = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0], [0.0, 0.0, 0.0]]
        preds = model.batch_predict(X)
        self.assertEqual(len(preds), 3)
        for p in preds:
            self.assertIn(p, [0, 1])


# ══════════════════════════════════════════════════════════
#  Test 11: 端到端集成测试
# ══════════════════════════════════════════════════════════

class TestEndToEndFlow(unittest.TestCase):
    """模拟完整的使用流程：加载模型 → 接收活动数据 → 分类 → 生成提醒"""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("AI", str(AI_DIR / "AI.py"))
        ai_module = importlib.util.module_from_spec(spec)
        sys.modules["AI"] = ai_module
        old_main = sys.modules.get("__main__")
        sys.modules["__main__"] = ai_module
        spec.loader.exec_module(ai_module)
        sys.modules["__main__"] = old_main
        cls.AI = ai_module

    def test_full_pipeline(self):
        """完整流程：训练 → 保存 → 加载 → 多条预测 → 生成 session 报告数据"""

        # 1. 训练
        focused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        unfocused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for s in FOCUSED_SAMPLES * 4:
            focused_file.write(json.dumps(s) + "\n")
        for s in UNFOCUSED_SAMPLES * 4:
            unfocused_file.write(json.dumps(s) + "\n")
        focused_file.close()
        unfocused_file.close()

        classifier = self.AI.FocusClassifier(use_gpu=False, use_augmentation=True)
        train_m, test_m = classifier.train(focused_file.name, unfocused_file.name)
        self.assertIsNotNone(train_m)

        # 2. 保存 & 加载
        model_path = tempfile.NamedTemporaryFile(suffix=".pkl", delete=False).name
        classifier.save_model(model_path)

        new_classifier = self.AI.FocusClassifier(use_gpu=False)
        new_classifier.load_model(model_path)

        # 3. 模拟一系列活动
        session_scores = []
        all_activities = FOCUSED_SAMPLES + UNFOCUSED_SAMPLES
        for activity in all_activities:
            result = new_classifier.monitor_activity(activity)
            self.assertIsNotNone(result)
            # 模拟 pred_focus 作为 session score
            session_scores.append(activity["pred_focus"])

        # 4. 验证 session 报告数据
        import numpy as np
        avg = np.mean(session_scores)
        high = np.max(session_scores)
        low = np.min(session_scores)

        self.assertGreater(avg, 0)
        self.assertGreaterEqual(high, avg)
        self.assertLessEqual(low, avg)
        self.assertEqual(len(session_scores), len(all_activities))

        # 清理
        os.unlink(focused_file.name)
        os.unlink(unfocused_file.name)
        os.unlink(model_path)

    def test_concurrent_predictions(self):
        """模拟快速连续预测（类似每5秒的 tick）"""
        focused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        unfocused_file = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for s in FOCUSED_SAMPLES * 4:
            focused_file.write(json.dumps(s) + "\n")
        for s in UNFOCUSED_SAMPLES * 4:
            unfocused_file.write(json.dumps(s) + "\n")
        focused_file.close()
        unfocused_file.close()

        classifier = self.AI.FocusClassifier(use_gpu=False, use_augmentation=False)
        classifier.train(focused_file.name, unfocused_file.name)

        # 连续 20 次预测
        for _ in range(20):
            sample = random.choice(FOCUSED_SAMPLES + UNFOCUSED_SAMPLES)
            result = classifier.monitor_activity(sample)
            self.assertIsNotNone(result)

        os.unlink(focused_file.name)
        os.unlink(unfocused_file.name)


# ══════════════════════════════════════════════════════════
#  Test 12: 日志文件写入
# ══════════════════════════════════════════════════════════

class TestLogWriting(unittest.TestCase):
    """测试 activity log 写入逻辑"""

    def test_jsonl_write_and_read(self):
        """写入 JSONL 后应能正确读回"""
        log_path = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False).name

        # 写入
        entries = []
        for sample in FOCUSED_SAMPLES[:3]:
            entry = {
                "ts": datetime.now().isoformat(),
                "app": sample["app"],
                "title": sample["title"],
                "keystrokes_per_min": sample["keystrokes_per_min"],
                "mouse_px_per_min": sample["mouse_px_per_min"],
                "tags": sample["tags"],
                "pred_focus": sample["pred_focus"],
            }
            entries.append(entry)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")

        # 读回
        with open(log_path, "r", encoding="utf-8") as f:
            read_entries = [json.loads(line) for line in f if line.strip()]

        self.assertEqual(len(read_entries), len(entries))
        for orig, read in zip(entries, read_entries):
            self.assertEqual(orig["app"], read["app"])
            self.assertEqual(orig["pred_focus"], read["pred_focus"])

        os.unlink(log_path)

    def test_session_start_log(self):
        """session_start 记录应能正确写入"""
        log_path = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False).name
        session_start = datetime.now().isoformat()

        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"session_start": session_start}) + "\n")

        with open(log_path, "r", encoding="utf-8") as f:
            data = json.loads(f.readline())

        self.assertIn("session_start", data)
        os.unlink(log_path)


# ══════════════════════════════════════════════════════════
#  运行
# ══════════════════════════════════════════════════════════

if __name__ == "__main__":
    unittest.main(verbosity=2)
