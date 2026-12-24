#!/usr/bin/env python3
"""The collections helper against throwaway folders; nothing of yours is read or changed."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HELPER = Path(__file__).resolve().parents[1] / 'collection_store.py'

with tempfile.TemporaryDirectory(prefix='theme-collections-test-') as folder:
    home = Path(folder)
    stock, user, dotfiles = home / 'stock', home / '.config/omarchy/themes', home / 'dotfiles'
    for path in (stock / 'nord', user / 'My Theme', user / 'c++', dotfiles):
        path.mkdir(parents=True)
    config = home / '.config/omarchy/theme-collections.json'
    env = dict(os.environ, HOME=str(home))

    def helper(action, payload=None):
        command = [sys.executable, str(HELPER), action, '--config', str(config), '--stock', str(stock)]
        if payload is not None:
            command.insert(3, '-' if action == 'save' else payload)
        text = json.dumps(payload) + '\n' if action == 'save' else None
        return json.loads(subprocess.run(command, input=text, env=env, capture_output=True, text=True).stdout)

    def data(favorites):
        return {'version': 1, 'favorites': favorites, 'collections': []}

    # Any folder name Omarchy accepts can be saved; paths and hidden names can't.
    assert helper('save', data(['nord', 'My Theme', 'c++']))['data']['favorites'] == ['nord', 'My Theme', 'c++']
    for bad in ('', '.', '..', '../x', '/etc', '.hidden', 'a\nb'):
        assert 'error' in helper('save', data([bad])), bad
        assert 'error' in helper('uninstall', bad), bad

    # A linked file stays a link, and keeps its permissions.
    real = dotfiles / 'collections.json'
    config.replace(real)
    real.chmod(0o644)
    config.symlink_to(real)
    helper('save', data(['nord']))
    assert config.is_symlink() and json.loads(real.read_text())['favorites'] == ['nord']
    assert real.stat().st_mode & 0o777 == 0o644
    assert sorted(p.name for p in dotfiles.iterdir()) == ['collections.json']

    # A broken file: the themes still load, the message names the file, and no save touches it.
    for broken in ('', '{"version": 1,', '[]', '{"version": 1, "favorites": [".."]}'):
        real.write_text(broken)
        loaded = helper('load')
        assert loaded['data']['stock'] == ['nord'] and loaded['data']['installed'] == ['My Theme', 'c++'], loaded
        assert '~/.config/omarchy/theme-collections.json' in loaded['unreadable'] and '.json.bak' in loaded['unreadable'], loaded
        assert 'error' in helper('save', data(['nord'])) and real.read_text() == broken
    config.unlink()
    assert 'unreadable' not in helper('load')
print('collection_store.py: PASS')
