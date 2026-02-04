"""pytest conftest — 全局配置"""
import sys
from unittest.mock import MagicMock

# Mock Windows-only modules so tests can run on any platform
for mod in [
    "win32gui", "win32process", "win32com", "win32com.client",
    "pynput", "pynput.keyboard", "pynput.mouse",
    "psutil",
]:
    if mod not in sys.modules:
        sys.modules[mod] = MagicMock()

# Mock torch if not available (AI.py uses nn.Module at class-definition level)
try:
    import torch  # noqa: F401
except ImportError:
    _torch_mock = MagicMock()
    # nn.Module must be a real class so class inheritance works
    class _FakeModule:
        def __init__(self, *a, **kw): pass
        def parameters(self): return []
        def to(self, *a, **kw): return self
        def train(self, *a, **kw): pass
        def eval(self, *a, **kw): pass
        def cpu(self): return self
    _torch_mock.nn.Module = _FakeModule
    _torch_mock.nn.Sequential = MagicMock(return_value=MagicMock())
    _torch_mock.nn.Linear = MagicMock(return_value=MagicMock())
    _torch_mock.nn.BatchNorm1d = MagicMock(return_value=MagicMock())
    _torch_mock.nn.ReLU = MagicMock(return_value=MagicMock())
    _torch_mock.nn.Dropout = MagicMock(return_value=MagicMock())
    _torch_mock.nn.Sigmoid = MagicMock(return_value=MagicMock())
    _torch_mock.nn.BCELoss = MagicMock(return_value=MagicMock())
    _torch_mock.optim.Adam = MagicMock(return_value=MagicMock())
    _torch_mock.FloatTensor = MagicMock()
    _torch_mock.cuda.is_available = MagicMock(return_value=False)
    _torch_mock.device = MagicMock()
    _torch_mock.tensor = MagicMock()

    class _FakeDataset:
        def __init__(self, *a, **kw): pass
        def __len__(self): return 0
        def __getitem__(self, idx): return None, None

    _torch_mock.utils.data.Dataset = _FakeDataset
    _torch_mock.utils.data.DataLoader = MagicMock(return_value=[])

    sys.modules["torch"] = _torch_mock
    sys.modules["torch.nn"] = _torch_mock.nn
    sys.modules["torch.optim"] = _torch_mock.optim
    sys.modules["torch.utils"] = _torch_mock.utils
    sys.modules["torch.utils.data"] = _torch_mock.utils.data
