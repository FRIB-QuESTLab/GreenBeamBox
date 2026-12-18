from vacube import configuration


def test_unconfirmed_existing_folder_is_blocked(tmp_path):
    settings = configuration.default_settings()
    settings['log_root'] = str(tmp_path)
    assert configuration.recording_folder_problem(settings, 'xgs')
    assert not (tmp_path / 'agilent_xgs_600').exists()


def test_confirmed_folder_is_checked(tmp_path):
    settings = configuration.default_settings()
    settings['log_root'] = settings['confirmed_log_root'] = str(tmp_path)
    assert not configuration.recording_folder_problem(settings, 'xgs')
    assert list((tmp_path / 'agilent_xgs_600').iterdir()) == []
    settings['log_root'] = str(tmp_path / 'other')
    assert configuration.recording_folder_problem(settings, 'xgs')


def test_missing_confirmed_root_is_not_created(tmp_path):
    settings = configuration.default_settings()
    root = tmp_path / 'missing'
    settings['log_root'] = settings['confirmed_log_root'] = str(root)
    assert configuration.recording_folder_problem(settings, 'xgs')
    assert not root.exists()


def test_old_settings_require_confirmation(tmp_path):
    settings = configuration.default_settings()
    del settings['confirmed_log_root']
    settings['log_root'] = str(tmp_path)
    path = tmp_path / 'settings.json'
    configuration.save(settings, path)
    assert configuration.recording_folder_problem(configuration.load(path), 'xgs')
