"""
UI automation framework building blocks.

The framework is intentionally independent from REST views. It can consume
Django models, plain dictionaries, or generated JSON from an AI planning step.
"""

from .artifacts import ArtifactManager
from .compiler import (
    CompiledCase,
    NaturalLanguageStepParser,
    PageObjectPlanCompiler,
    ScriptCaseCompiler,
)
from .config import RuntimeEnvironment
from .elements import ElementLocator, UIElement, ElementRepository
from .page_objects import PageDefinition, PageObjectGenerator
from .runtime import AutomationRuntime

__all__ = [
    "ArtifactManager",
    "AutomationRuntime",
    "CompiledCase",
    "ElementLocator",
    "ElementRepository",
    "NaturalLanguageStepParser",
    "PageObjectPlanCompiler",
    "PageDefinition",
    "PageObjectGenerator",
    "RuntimeEnvironment",
    "ScriptCaseCompiler",
    "UIElement",
]
