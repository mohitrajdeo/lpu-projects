"""Restart safeguards: no real processes are signalled by these tests."""
import sys
from pathlib import Path
from unittest.mock import patch
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import start_demo

def test_other_project_is_never_stopped():
    with patch.object(start_demo,'listener_pids',return_value=[123]), \
         patch.object(start_demo,'process_directory',return_value=Path('/private/tmp/other-project')), \
         patch.object(start_demo.os,'kill') as kill:
        with pytest.raises(RuntimeError,match='another application'):start_demo.restart_project_server()
        kill.assert_not_called()

def test_only_verified_project_server_is_stopped():
    with patch.object(start_demo,'listener_pids',side_effect=[[123],[]]), \
         patch.object(start_demo,'process_directory',return_value=start_demo.ROOT), \
         patch.object(start_demo.os,'kill') as kill:
        start_demo.restart_project_server()
        kill.assert_called_once_with(123,start_demo.signal.SIGTERM)

def test_mixed_ownership_prevents_partial_shutdown():
    with patch.object(start_demo,'listener_pids',return_value=[123,456]), \
         patch.object(start_demo,'process_directory',side_effect=[start_demo.ROOT,Path('/private/tmp/other')]), \
         patch.object(start_demo.os,'kill') as kill:
        with pytest.raises(RuntimeError):start_demo.restart_project_server()
        kill.assert_not_called()
