"""Reusable native Python functions, packaged as Semantic Kernel plugins.

Each class is one plugin; each method marked with @kernel_function is one function the kernel can invoke.
They can be used one by one, or connected into a function chain by the service wrapper.
"""
from .common import EDAInputError
from .data_cleaner import DataCleanerPlugin
from .data_loader import BUILTIN_DATASETS, DataLoaderPlugin
from .data_profiler import DataProfilerPlugin
from .insight_generator import InsightPlugin
from .report_builder import ReportPlugin
from .statistics_analyzer import StatisticsPlugin

# plugin name used by the kernel -> plugin object
PLUGINS = {
    "DataLoader": DataLoaderPlugin,
    "DataProfiler": DataProfilerPlugin,
    "DataCleaner": DataCleanerPlugin,
    "StatisticsAnalyzer": StatisticsPlugin,
    "InsightGenerator": InsightPlugin,
    "ReportBuilder": ReportPlugin,
}

__all__ = ["PLUGINS", "BUILTIN_DATASETS", "EDAInputError"]
