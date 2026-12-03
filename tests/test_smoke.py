import importlib


# ---------- package ----------
def test_underwriting_package_imports_without_error():
    assert importlib.import_module("underwriting").__name__ == "underwriting"
