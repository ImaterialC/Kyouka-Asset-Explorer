from importlib import import_module

__version__ = "1.1.7"

_EXPORT_MODULES = {
    "Config": ".config",
    "DownloadMode": ".config",
    "HAS_UNITYPY": ".config",
    "RuntimeSettings": ".config",
    "DatamineCallbacks": ".dataminer",
    "DataminePreview": ".dataminer",
    "Dataminer": ".dataminer",
    "DatamineSummary": ".dataminer",
    "ParserLabReport": ".parser_lab",
    "ParserLabStage": ".parser_lab",
    "format_parser_lab_summary": ".parser_lab",
    "run_parser_lab": ".parser_lab",
    "save_parser_lab_report": ".parser_lab",
}

__all__ = [  # noqa: RUF022
    "__version__",
    "Config",
    "Dataminer",
    "DatamineCallbacks",
    "DataminePreview",
    "DatamineSummary",
    "DownloadMode",
    "HAS_UNITYPY",
    "RuntimeSettings",
    "ParserLabReport",
    "ParserLabStage",
    "format_parser_lab_summary",
    "run_parser_lab",
    "save_parser_lab_report",
]


def __getattr__(name):
    module_name = _EXPORT_MODULES.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module_name, __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
