"""官方 API 通道:错误分类、差异、冲突、演练。用假的 aws,不联网。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import quick_api as api  # noqa: E402


def aws_error(name, text=""):
    return api.classify(f"An error occurred ({name}) when calling the X operation: {text}")


def test_errors_are_sorted_into_retry_unavailable_and_failed():
    assert aws_error("ThrottlingException").code == api.EXIT_RETRY
    assert aws_error("AccessDeniedException").code == api.EXIT_UNAVAILABLE
    assert aws_error("ExpiredTokenException").code == api.EXIT_UNAVAILABLE
    assert aws_error("InvalidParameterValueException").code == 1


@pytest.mark.parametrize("bad", ["", "a/b", "../x", "abc\n", "a b"])
def test_ids_are_checked(bad):
    with pytest.raises(api.ApiError) as e:
        api.need_id(bad)
    assert e.value.code == 2


def test_diff_points_at_the_changed_place():
    assert api.json_diff({"a": [1, {"b": 2}], "x": 1}, {"a": [1, {"b": 3}], "y": 1}) == ["~ a[1].b: 2 → 3", "- x", "+ y"]


def test_readback_ignores_server_defaults_but_not_losses():
    assert api.lost({"a": 1}, {"a": 1, "added": 0}) == []
    assert api.lost({"a": {"b": 1}, "c": []}, {"a": {}}) == [".a.b"]


def test_dataset_with_unknown_fields_is_not_written_back():
    assert api.dataset_body({"Name": "n", "Arn": "x"}, {"Name"}) == {"Name": "n"}
    with pytest.raises(api.ApiError, match="RowLevelSomething"):
        api.dataset_body({"Name": "n", "RowLevelSomething": 1}, {"Name"})


class FakeAws:
    """一个仪表板,版本号随写入递增。"""
    account = "0" * 12

    def __init__(self, version=3):
        self.version, self.definition, self.writes = version, {"Sheets": [1]}, []


@pytest.fixture
def folder(tmp_path, monkeypatch):
    aws = FakeAws()
    monkeypatch.setattr(api, "fetch", lambda a, k, r, v=None: {"definition": a.definition, "name": "演示", "stamp": str(a.version), "extra": {}, "status": "OK", "errors": []})
    api.pull(aws, "dashboard", "d1", str(tmp_path / "w"))
    (tmp_path / "w" / "definition.json").write_text(json.dumps({"Sheets": [2]}))

    def qs(op, *a, body=None):
        aws.writes.append(op)
        aws.version += 1
        aws.definition = body["Definition"]
        return {"VersionArn": f"arn:x/version/{aws.version}"}
    aws.qs = qs
    return aws, str(tmp_path / "w")


def test_push_is_a_rehearsal_without_yes(folder, capsys):
    aws, d = folder
    api.push(aws, d, yes=False)
    assert not aws.writes and "演练" in capsys.readouterr().out


def test_push_backs_up_then_writes(folder):
    aws, d = folder
    api.push(aws, d, yes=True)
    assert aws.writes == ["update-dashboard"]
    kept = os.listdir(os.path.join(d, "backups"))
    assert len(kept) == 1 and json.load(open(os.path.join(d, "backups", kept[0]))) == {"Sheets": [1]}


def test_push_refuses_when_someone_else_changed_it(folder):
    aws, d = folder
    aws.version += 1
    with pytest.raises(api.ApiError, match="改过"):
        api.push(aws, d, yes=True)
    assert not aws.writes


def test_pull_never_overwrites_local_edits(folder):
    aws, d = folder
    with pytest.raises(api.ApiError) as e:
        api.pull(aws, "dashboard", "d1", d)
    assert e.value.code == 2


def test_delete_needs_the_exact_name(folder):
    aws, _ = folder
    aws.qs = lambda *a, **k: pytest.fail("名字不对还是删了")
    with pytest.raises(api.ApiError) as e:
        api.delete(aws, "dashboard", "d1", "演", yes=True)
    assert e.value.code == 2
