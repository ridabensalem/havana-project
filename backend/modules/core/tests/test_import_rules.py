from config.import_rules import find_violations


def test_another_modules_api_may_be_imported():
    assert find_violations([("modules.beds.services", "modules.guests.api")]) == []


def test_another_modules_private_files_may_not_be_imported():
    bad = ("modules.beds.services", "modules.guests.models")
    assert find_violations([bad]) == [bad]


def test_own_files_and_core_may_be_imported():
    imports = [
        ("modules.beds.api", "modules.beds.services"),
        ("modules.beds.services", "modules.core.clock"),
    ]
    assert find_violations(imports) == []


def test_core_imports_no_other_module_not_even_its_api():
    bad = ("modules.core.views", "modules.access.api")
    assert find_violations([bad]) == [bad]
