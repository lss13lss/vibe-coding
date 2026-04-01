from newsbot.app import run_once, run_schedule


def test_imports():
    assert callable(run_once)
    assert callable(run_schedule)
